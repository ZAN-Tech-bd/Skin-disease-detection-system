"""Evaluate skin_model.pt on dataset/test and write metrics + graphs to reports/."""
import glob, itertools, json, os
import numpy as np
import torch
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from torchvision import datasets
from sklearn.metrics import (classification_report, confusion_matrix,
                             accuracy_score, precision_recall_fscore_support)
import common

OUT = common.REPORT_DIR
os.makedirs(OUT, exist_ok=True)
device = common.get_device()
paths = sorted(glob.glob(os.path.join(common.MODEL_DIR, "*.pt")))
assert paths, "no models/*.pt - run train.py first"

train_folder = datasets.ImageFolder(os.path.join(common.DATASET_DIR, "train"))
test_folder = datasets.ImageFolder(os.path.join(common.DATASET_DIR, "test"))
class_names = train_folder.classes
assert test_folder.classes == class_names, "test classes differ from training classes"
_, va_idx = common.split_indices(np.array(train_folder.targets))
y_val = np.array(train_folder.targets)[va_idx]
y_true = np.array(test_folder.targets)


def run_probs(model, size, mean, std, samples, idx=None):
    ds = common.ImageList(samples, common.eval_transform(size, mean, std), size)
    order = list(range(len(ds))) if idx is None else list(idx)
    dl = common.ThreadLoader(ds, 32, lambda: order, workers=8); dl._n = len(order)
    return np.concatenate([common.predict_batch(model, x.to(device), tta=True).cpu().numpy() for x, _ in dl])


val_p, test_p, names = {}, {}, []
for p in paths:
    ck = common.load_checkpoint(p, device)
    n = ck["name"]; names.append(n)
    cache = f"{OUT}/probs_{n}.npz"
    if os.path.exists(cache) and os.path.getmtime(cache) > os.path.getmtime(p):
        z = np.load(cache); val_p[n], test_p[n] = z["val"], z["test"]
    else:
        print("Predicting with", n, ck["arch"], "size", ck["size"], flush=True)
        val_p[n] = run_probs(ck["model"], ck["size"], ck["mean"], ck["std"], train_folder.samples, va_idx)
        test_p[n] = run_probs(ck["model"], ck["size"], ck["mean"], ck["std"], test_folder.samples)
        np.savez(cache, val=val_p[n], test=test_p[n])
    del ck; torch.cuda.empty_cache()

# ---- hybrid ensemble: weighted soft voting, weights tuned on the validation split only ----
def nll(pr, y): return float(-np.mean(np.log(pr[np.arange(len(y)), y] + 1e-9)))
best_w, best_key = None, None
grid = np.arange(0, 1.0001, 0.1)
for w in itertools.product(grid, repeat=len(names)):
    if abs(sum(w) - 1) > 1e-6: continue
    pr = sum(wi * val_p[n] for wi, n in zip(w, names))
    key = (nll(pr, y_val), -accuracy_score(y_val, pr.argmax(1)))
    if best_key is None or key < best_key: best_key, best_w = key, w
weights = {n: round(float(w), 2) for n, w in zip(names, best_w)}
print("Ensemble weights (chosen on validation):", weights)
json.dump({"weights": weights, "members": names}, open(common.ENSEMBLE_FILE, "w"), indent=2)

probs = sum(weights[n] * test_p[n] for n in names)
y_pred = probs.argmax(1)
per_model = {n: float(accuracy_score(y_true, test_p[n].argmax(1))) for n in names}
print("Single-model test accuracy:", per_model)
np.save(f"{OUT}/test_probs.npy", probs)

acc = accuracy_score(y_true, y_pred)
top3 = float(np.mean([t in np.argsort(p)[-3:] for t, p in zip(y_true, probs)]))
top5 = float(np.mean([t in np.argsort(p)[-5:] for t, p in zip(y_true, probs)]))
p, r, f, _ = precision_recall_fscore_support(y_true, y_pred, average="macro", zero_division=0)
pw, rw, fw, _ = precision_recall_fscore_support(y_true, y_pred, average="weighted", zero_division=0)
report_txt = classification_report(y_true, y_pred, target_names=class_names, zero_division=0)
summary = {"ensemble_members": weights, "single_model_test_accuracy": per_model,
           "test_images": int(len(y_true)), "accuracy": acc, "top3_accuracy": top3, "top5_accuracy": top5,
           "macro_precision": p, "macro_recall": r, "macro_f1": f,
           "weighted_precision": pw, "weighted_recall": rw, "weighted_f1": fw}
json.dump(summary, open(f"{OUT}/summary.json", "w"), indent=2)
open(f"{OUT}/classification_report.txt", "w").write(report_txt)
print(report_txt); print(json.dumps(summary, indent=2))

# Model comparison chart
fig, ax = plt.subplots(figsize=(8, 4.5))
labels = names + ["HYBRID ENSEMBLE"]; vals = [per_model[n] * 100 for n in names] + [acc * 100]
bars = ax.bar(labels, vals, color=["#94a3b8"] * len(names) + ["#0F766E"])
for b_, v in zip(bars, vals): ax.text(b_.get_x() + b_.get_width() / 2, v + .3, f"{v:.1f}%", ha="center")
ax.set_ylim(min(vals) - 8, max(vals) + 4); ax.set_ylabel("test accuracy (%)"); ax.set_title("Single models vs hybrid ensemble")
plt.xticks(rotation=15); plt.tight_layout(); plt.savefig(f"{OUT}/model_comparison.png", dpi=130); plt.close()

short = [c if len(c) < 28 else c[:26] + ".." for c in class_names]

# Training curves (one line per model)
fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
for n in names:
    hp = f"{OUT}/history_{n}.json"
    if os.path.exists(hp):
        h = json.load(open(hp)); ep = range(1, len(h["train_loss"]) + 1)
        ax[0].plot(ep, h["ema_val_accuracy"], label=n); ax[1].plot(ep, h["train_loss"], label=n)
ax[0].set_title("Validation accuracy (EMA weights)"); ax[1].set_title("Training loss (with mixup/cutmix)")
for a_ in ax: a_.set_xlabel("epoch"); a_.legend(); a_.grid(alpha=.3)
plt.tight_layout(); plt.savefig(f"{OUT}/training_curves.png", dpi=130); plt.close()

# Confusion matrix
cm = confusion_matrix(y_true, y_pred)
cmn = cm / cm.sum(1, keepdims=True).clip(min=1)
fig, ax = plt.subplots(figsize=(13, 11))
im = ax.imshow(cmn, cmap="Blues", vmin=0, vmax=1)
ax.set_xticks(range(len(short))); ax.set_yticks(range(len(short)))
ax.set_xticklabels(short, rotation=90, fontsize=7); ax.set_yticklabels(short, fontsize=7)
for i in range(len(short)):
    for j in range(len(short)):
        if cm[i, j]: ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=6,
                             color="white" if cmn[i, j] > .5 else "black")
ax.set_xlabel("Predicted"); ax.set_ylabel("True"); ax.set_title("Confusion matrix (counts; colour = row-normalised)")
plt.colorbar(im, fraction=.04); plt.tight_layout(); plt.savefig(f"{OUT}/confusion_matrix.png", dpi=130); plt.close()

# Per-class precision / recall / F1
pc, rc, fc, _ = precision_recall_fscore_support(y_true, y_pred, zero_division=0)
order = np.argsort(fc)
fig, ax = plt.subplots(figsize=(11, 8)); y = np.arange(len(order)); w = .27
ax.barh(y - w, pc[order], w, label="precision"); ax.barh(y, rc[order], w, label="recall")
ax.barh(y + w, fc[order], w, label="F1")
ax.set_yticks(y); ax.set_yticklabels([short[i] for i in order], fontsize=8)
ax.set_xlim(0, 1); ax.legend(); ax.grid(axis="x", alpha=.3); ax.set_title("Per-class metrics (test set)")
plt.tight_layout(); plt.savefig(f"{OUT}/per_class_metrics.png", dpi=130); plt.close()

# Confidence histogram
conf = probs.max(1); ok = y_pred == y_true
fig, ax = plt.subplots(figsize=(7, 4.5))
ax.hist(conf[ok], bins=20, alpha=.7, label="correct"); ax.hist(conf[~ok], bins=20, alpha=.7, label="wrong")
ax.set_xlabel("max softmax confidence"); ax.set_ylabel("images"); ax.legend(); ax.set_title("Confidence distribution")
plt.tight_layout(); plt.savefig(f"{OUT}/confidence_hist.png", dpi=130); plt.close()
print("Reports written to", OUT)
