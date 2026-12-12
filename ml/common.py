"""Shared helpers: model building, checkpoint loading, preprocessing, ensemble prediction."""
import glob
import json
import math
import os
import numpy as np
import torch
from PIL import Image, ImageOps
from torchvision import transforms as T

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # project root
MODEL_DIR = os.path.join(ROOT, "models")
DATASET_DIR = os.path.join(ROOT, "dataset")
REPORT_DIR = os.path.join(ROOT, "reports")
CLASS_NAMES_FILE = os.path.join(ROOT, "class_names.json")
ENSEMBLE_FILE = os.path.join(MODEL_DIR, "ensemble.json")
DEFAULT_ARCH = "convnext_tiny.fb_in22k_ft_in1k"
DEFAULT_SIZE = 224
MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


def get_device():
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def model_stats(arch):
    """Normalisation mean/std the pretrained weights expect."""
    import timm
    cfg = timm.get_pretrained_cfg(arch)
    return tuple(cfg.mean), tuple(cfg.std)


def build_model(arch, num_classes, pretrained=True, drop_path=0.1):
    import timm
    return timm.create_model(arch, pretrained=pretrained, num_classes=num_classes,
                             drop_rate=0.3, drop_path_rate=drop_path)


def eval_transform(size, mean=MEAN, std=STD):
    # resize slightly larger then centre-crop, same as ImageNet evaluation protocol
    return T.Compose([T.Resize(int(size * 1.14)), T.CenterCrop(size),
                      T.ToTensor(), T.Normalize(mean, std)])


def split_indices(targets, seed=42):
    """Same 90/10 stratified train/validation split for training and evaluation."""
    from sklearn.model_selection import train_test_split
    return train_test_split(np.arange(len(targets)), test_size=0.10, stratify=targets, random_state=seed)


def load_checkpoint(path, device=None):
    """Returns dict(model, class_names, size, mean, std, arch, name)."""
    device = device or get_device()
    ck = torch.load(path, map_location="cpu", weights_only=False)
    model = build_model(ck["arch"], len(ck["class_names"]), pretrained=False)
    model.load_state_dict(ck["state_dict"])
    model.to(device).eval()
    return {"model": model, "class_names": ck["class_names"], "size": ck["img_size"],
            "mean": tuple(ck.get("mean", MEAN)), "std": tuple(ck.get("std", STD)),
            "arch": ck["arch"], "name": os.path.splitext(os.path.basename(path))[0]}


def load_ensemble(device=None):
    """Loads every models/*.pt. Weights come from models/ensemble.json (if present), else equal.
    Returns (list of member dicts with 'weight', class_names)."""
    paths = sorted(glob.glob(os.path.join(MODEL_DIR, "*.pt")))
    if not paths:
        raise FileNotFoundError("no models/*.pt found - run train.py first")
    weights = {}
    if os.path.exists(ENSEMBLE_FILE):
        weights = json.load(open(ENSEMBLE_FILE))["weights"]
    members = [load_checkpoint(p, device) for p in paths]
    for m in members:
        m["weight"] = float(weights.get(m["name"], 1.0 if not weights else 0.0))
    members = [m for m in members if m["weight"] > 0]
    total = sum(m["weight"] for m in members)
    for m in members:
        m["weight"] /= total
    return members, members[0]["class_names"]


@torch.no_grad()
def predict_batch(model, x, tta=True):
    """x: normalised batch tensor on the model's device. Returns softmax probabilities.
    Test-time augmentation = average of the image and its horizontal flip."""
    with torch.autocast(device_type=x.device.type, enabled=x.device.type == "cuda"):
        logits = model(x).float()
        if tta:
            logits = (logits + model(torch.flip(x, dims=[3])).float()) / 2
    return torch.softmax(logits, dim=1)


def predict_image(members, pil_image, tta=True):
    """Weighted soft-voting over all ensemble members. Returns probability vector."""
    img = ImageOps.exif_transpose(pil_image).convert("RGB")
    out = 0.0
    for m in members:
        device = next(m["model"].parameters()).device
        x = eval_transform(m["size"], m["mean"], m["std"])(img).unsqueeze(0).to(device)
        out = out + m["weight"] * predict_batch(m["model"], x, tta)[0].cpu().numpy()
    return out


class ImageList:
    """Image dataset that decodes with PIL (JPEG draft mode for speed)."""
    def __init__(self, samples, transform, size):
        self.samples, self.transform, self.size = samples, transform, size
    def __len__(self):
        return len(self.samples)
    def __getitem__(self, i):
        path, label = self.samples[i]
        img = Image.open(path)
        img.draft("RGB", (self.size * 2, self.size * 2))
        return self.transform(img.convert("RGB")), label


class ThreadLoader:
    """Multi-threaded batch loader (threads, not processes: some Windows PCs have a small paging
    file and cannot start several PyTorch worker processes). PIL releases the GIL while decoding."""
    def __init__(self, ds, batch, indices_fn, workers=8, drop_last=False):
        self.ds, self.batch, self.indices_fn, self.workers, self.drop_last = ds, batch, indices_fn, workers, drop_last
    def _batches(self):
        idx = list(self.indices_fn())
        out = [idx[i:i + self.batch] for i in range(0, len(idx), self.batch)]
        return out[:-1] if self.drop_last and len(out[-1]) < self.batch else out
    def __len__(self):
        return self._n // self.batch if self.drop_last else math.ceil(self._n / self.batch)
    def _load(self, ids):
        items = [self.ds[i] for i in ids]
        return torch.stack([x for x, _ in items]), torch.tensor([y for _, y in items])
    def __iter__(self):
        from concurrent.futures import ThreadPoolExecutor
        from collections import deque
        batches = self._batches()
        with ThreadPoolExecutor(self.workers) as ex:
            q = deque(); it = iter(batches)
            for _ in range(self.workers + 2):
                b = next(it, None)
                if b is not None: q.append(ex.submit(self._load, b))
            while q:
                yield q.popleft().result()
                b = next(it, None)
                if b is not None: q.append(ex.submit(self._load, b))
