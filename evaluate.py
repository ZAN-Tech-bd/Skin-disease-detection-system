"""Evaluate skin_model.pt on dataset/test and write metrics + graphs to reports/."""
import json, os
import numpy as np
import torch
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from torchvision import datasets
from sklearn.metrics import (classification_report, confusion_matrix,
                             accuracy_score, precision_recall_fscore_support)
import common

OUT = "reports"
os.makedirs(OUT, exist_ok=True)
device = common.get_device()
model, class_names, size = common.load_checkpoint(device=device)

folder = datasets.ImageFolder("dataset/test")
assert folder.classes == class_names, "test classes differ from training classes"
ds = common.ImageList(folder.samples, common.eval_transform(size), size)
dl = common.ThreadLoader(ds, 64, lambda: range(len(ds)), workers=8)
dl._n = len(ds)

probs, y_true = [], []
for x, y in dl:
    probs.append(common.predict_batch(model, x.to(device), tta=True).cpu().numpy())
    y_true.append(y.numpy())
probs = np.concatenate(probs); y_true = np.concatenate(y_true); y_pred = probs.argmax(1)
np.save(f"{OUT}/test_probs.npy", probs)

acc = accuracy_score(y_true, y_pred)
top3 = float(np.mean([t in np.argsort(p)[-3:] for t, p in zip(y_true, probs)]))
top5 = float(np.mean([t in np.argsort(p)[-5:] for t, p in zip(y_true, probs)]))
p, r, f, _ = precision_recall_fscore_support(y_true, y_pred, average="macro", zero_division=0)
pw, rw, fw, _ = precision_recall_fscore_support(y_true, y_pred, average="weighted", zero_division=0)
report_txt = classification_report(y_true, y_pred, target_names=class_names, zero_division=0)
summary = {"model": torch.load(common.MODEL_PATH, map_location="cpu", weights_only=False)["arch"],
           "test_images": int(len(y_true)), "accuracy": acc, "top3_accuracy": top3, "top5_accuracy": top5,
           "macro_precision": p, "macro_recall": r, "macro_f1": f,
           "weighted_precision": pw, "weighted_recall": rw, "weighted_f1": fw}
json.dump(summary, open(f"{OUT}/summary.json", "w"), indent=2)
open(f"{OUT}/classification_report.txt", "w").write(report_txt)
print(report_txt); print(json.dumps(summary, indent=2))

short = [c if len(c) < 28 else c[:26] + ".." for c in class_names]

# Training curves
if os.path.exists("reports_history.json"):
    h = json.load(open("reports_history.json"))
    ep = range(1, len(h["train_loss"]) + 1)
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
    ax[0].plot(ep, h["val_accuracy"], label="validation (raw weights)")
    ax[0].plot(ep, h["ema_val_accuracy"], label="validation (EMA weights)")
    ax[0].set_title("Validation accuracy"); ax[0].set_xlabel("epoch")
    ax[1].plot(ep, h["train_loss"], label="train loss (mixup/cutmix)")
    ax[1].plot(ep, h["val_loss"], label="validation loss")
    ax[1].set_title("Loss"); ax[1].set_xlabel("epoch")
    for a in ax: a.legend(); a.grid(alpha=.3)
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
