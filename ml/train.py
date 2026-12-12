"""Train a skin-disease classifier (PyTorch + timm), GPU if available.

Recipe (all aimed at higher accuracy than the first TensorFlow baseline):
  * ConvNeXt-Tiny pre-trained on ImageNet-22k (stronger transfer features than EfficientNetB0)
  * full fine-tuning with differential learning rates (small for backbone, larger for new head)
  * AdamW + weight decay, 1-epoch warm-up then cosine decay
  * strong augmentation: RandomResizedCrop, flips, rotation, colour jitter, TrivialAugment,
    RandomErasing + Mixup / CutMix with label smoothing
  * sqrt-inverse-frequency sampling for class imbalance
  * EMA (exponential moving average) of weights, mixed precision (AMP)
  * best checkpoint chosen on a held-out validation split (test set is never touched)
Usage: python train.py [--epochs 30] [--arch convnext_tiny.fb_in22k_ft_in1k] [--size 224] [--batch 32]
"""
import argparse, copy, json, math, os, time
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import WeightedRandomSampler
from torchvision import datasets, transforms as T
import common
from common import ImageList, ThreadLoader


def main():
    # heavy imports live here so DataLoader worker processes (Windows 'spawn') stay light
    from timm.data import Mixup
    from timm.loss import SoftTargetCrossEntropy
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--arch", default=common.DEFAULT_ARCH)
    ap.add_argument("--name", default=None, help="output name -> models/<name>.pt (default: from arch)")
    ap.add_argument("--size", type=int, default=common.DEFAULT_SIZE)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=1e-4, help="backbone LR (head uses 10x)")
    ap.add_argument("--workers", type=int, default=min(10, os.cpu_count() or 2), help="loader threads")
    ap.add_argument("--patience", type=int, default=8)
    a = ap.parse_args()
    name = a.name or a.arch.split(".")[0]
    os.makedirs(common.MODEL_DIR, exist_ok=True); os.makedirs(common.REPORT_DIR, exist_ok=True)
    mean, std = common.model_stats(a.arch)
    out_path = os.path.join(common.MODEL_DIR, name + ".pt")

    torch.manual_seed(42); np.random.seed(42)
    device = common.get_device()
    print("Device:", device, torch.cuda.get_device_name(0) if device.type == "cuda" else "(CPU - slow)")

    train_tf = T.Compose([
        T.RandomResizedCrop(a.size, scale=(0.5, 1.0), ratio=(0.8, 1.25)),
        T.RandomHorizontalFlip(), T.RandomVerticalFlip(), T.RandomRotation(20),
        T.TrivialAugmentWide(),
        T.ColorJitter(0.2, 0.2, 0.15, 0.02),
        T.ToTensor(), T.Normalize(mean, std),
        T.RandomErasing(p=0.25, scale=(0.02, 0.15)),
    ])
    folder = datasets.ImageFolder(os.path.join(common.DATASET_DIR, "train"))
    class_names = folder.classes
    json.dump(class_names, open(common.CLASS_NAMES_FILE, "w"))
    targets = np.array(folder.targets)

    # 90 / 10 stratified split of dataset/train -> train / validation
    tr_idx, va_idx = common.split_indices(targets)
    print(f"Classes: {len(class_names)} | train {len(tr_idx)} | val {len(va_idx)}")

    # Class imbalance: sample with weight ~ 1/sqrt(class count)
    counts = np.bincount(targets[tr_idx], minlength=len(class_names))
    w = (1.0 / np.sqrt(counts))[targets[tr_idx]]
    sampler = WeightedRandomSampler(torch.tensor(w, dtype=torch.double), len(tr_idx), replacement=True)  # yields positions in tr_idx

    train_ds = ImageList(folder.samples, train_tf, a.size)
    val_ds = ImageList(folder.samples, common.eval_transform(a.size, mean, std), a.size)
    train_dl = ThreadLoader(train_ds, a.batch, lambda: tr_idx[list(sampler)], a.workers, drop_last=True)
    train_dl._n = len(tr_idx)
    val_dl = ThreadLoader(val_ds, a.batch * 2, lambda: va_idx, a.workers)
    val_dl._n = len(va_idx)

    model = common.build_model(a.arch, len(class_names)).to(device)
    ema = copy.deepcopy(model).eval()
    for p in ema.parameters():
        p.requires_grad_(False)

    head_names = {n for n, _ in model.named_parameters() if n.startswith(("head.fc", "head.norm", "fc.", "classifier."))}
    head = [p for n, p in model.named_parameters() if n in head_names]
    body = [p for n, p in model.named_parameters() if n not in head_names]
    opt = torch.optim.AdamW([{"params": body, "lr": a.lr}, {"params": head, "lr": a.lr * 10}],
                            weight_decay=0.05)
    base_lrs = [a.lr, a.lr * 10]
    steps_per_epoch = len(train_dl); total = a.epochs * steps_per_epoch; warm = steps_per_epoch
    scaler = torch.amp.GradScaler(enabled=device.type == "cuda")
    mix = Mixup(mixup_alpha=0.2, cutmix_alpha=1.0, prob=0.8, switch_prob=0.5,
                label_smoothing=0.1, num_classes=len(class_names))
    crit = SoftTargetCrossEntropy()

    @torch.no_grad()
    def evaluate(m):
        m.eval(); correct = n = 0; loss = 0.0
        for x, y in val_dl:
            x, y = x.to(device, non_blocking=True), y.to(device, non_blocking=True)
            with torch.autocast(device_type=device.type, enabled=device.type == "cuda"):
                out = m(x).float()
            loss += nn.functional.cross_entropy(out, y, reduction="sum").item()
            correct += (out.argmax(1) == y).sum().item(); n += len(y)
        return correct / n, loss / n

    hist = {"train_loss": [], "val_accuracy": [], "val_loss": [], "ema_val_accuracy": [], "ema_val_loss": []}
    best, bad, step = 0.0, 0, 0
    for ep in range(1, a.epochs + 1):
        model.train(); t0 = time.time(); run = 0.0
        for x, y in train_dl:
            lr_scale = (step + 1) / warm if step < warm else 0.5 * (1 + math.cos(math.pi * (step - warm) / (total - warm)))
            for g, b in zip(opt.param_groups, base_lrs):
                g["lr"] = b * max(lr_scale, 0.01)
            x, y = x.to(device, non_blocking=True), y.to(device, non_blocking=True)
            x, ys = mix(x, y)
            with torch.autocast(device_type=device.type, enabled=device.type == "cuda"):
                loss = crit(model(x).float(), ys)
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.unscale_(opt); nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            scaler.step(opt); scaler.update()
            decay = min(0.999, (1 + step) / (10 + step))
            with torch.no_grad():
                for pe, pm in zip(ema.parameters(), model.parameters()):
                    pe.mul_(decay).add_(pm.detach(), alpha=1 - decay)
                for be, bm in zip(ema.buffers(), model.buffers()):
                    be.copy_(bm)
            run += loss.item(); step += 1
        va, vl = evaluate(model); eva, evl = evaluate(ema)
        for k, v in zip(hist, [run / steps_per_epoch, va, vl, eva, evl]):
            hist[k].append(float(v))
        json.dump(hist, open(os.path.join(common.REPORT_DIR, f"history_{name}.json"), "w"))
        print(f"Epoch {ep:02d}/{a.epochs} | {time.time()-t0:.0f}s | train loss {run/steps_per_epoch:.3f} | "
              f"val acc {va:.3f} | EMA val acc {eva:.3f}", flush=True)
        score, src = (eva, ema) if eva >= va else (va, model)
        if score > best:
            best, bad = score, 0
            torch.save({"arch": a.arch, "img_size": a.size, "class_names": class_names,
                        "state_dict": copy.deepcopy(src.state_dict()), "val_accuracy": best,
                        "mean": mean, "std": std}, out_path)
            print(f"  saved {out_path} (val acc {best:.4f})", flush=True)
        else:
            bad += 1
            if bad >= a.patience:
                print("Early stopping."); break
    print(f"Done. Best validation accuracy: {best:.4f}. Train more models, then run: python evaluate.py")


if __name__ == "__main__":
    main()
