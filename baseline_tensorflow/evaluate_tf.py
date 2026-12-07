"""Evaluate skin_model.keras on dataset/test and write reports/ (metrics, graphs)."""
import json, os
import numpy as np
import tensorflow as tf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import (classification_report, confusion_matrix,
                             accuracy_score, precision_recall_fscore_support)

OUT = "reports"
os.makedirs(OUT, exist_ok=True)
class_names = json.load(open("class_names.json"))
model = tf.keras.models.load_model("skin_model.keras")
test_ds = tf.keras.utils.image_dataset_from_directory(
    "dataset/test", shuffle=False, image_size=(224, 224), batch_size=32,
    class_names=class_names)

probs = model.predict(test_ds, verbose=1)
y_true = np.concatenate([y.numpy() for _, y in test_ds])
y_pred = probs.argmax(1)
np.save(f"{OUT}/test_probs.npy", probs)

acc = accuracy_score(y_true, y_pred)
top3 = float(np.mean([t in np.argsort(p)[-3:] for t, p in zip(y_true, probs)]))
top5 = float(np.mean([t in np.argsort(p)[-5:] for t, p in zip(y_true, probs)]))
p, r, f, s = precision_recall_fscore_support(y_true, y_pred, average="macro", zero_division=0)
pw, rw, fw, _ = precision_recall_fscore_support(y_true, y_pred, average="weighted", zero_division=0)
report_txt = classification_report(y_true, y_pred, target_names=class_names, zero_division=0)
summary = {"test_images": int(len(y_true)), "accuracy": acc, "top3_accuracy": top3, "top5_accuracy": top5,
           "macro_precision": p, "macro_recall": r, "macro_f1": f,
           "weighted_precision": pw, "weighted_recall": rw, "weighted_f1": fw}
json.dump(summary, open(f"{OUT}/summary.json", "w"), indent=2)
open(f"{OUT}/classification_report.txt", "w").write(report_txt)
print(report_txt); print(json.dumps(summary, indent=2))

short = [c if len(c) < 28 else c[:26] + ".." for c in class_names]

# Training curves
if os.path.exists("reports_history.json"):
    h = json.load(open("reports_history.json"))
    ep = range(1, len(h["loss"]) + 1)
    st = [i + 1 for i, s_ in enumerate(h["stage"]) if i and s_ != h["stage"][i - 1]]
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
    for a, k, t in zip(ax, ["accuracy", "loss"], ["Accuracy", "Loss"]):
        a.plot(ep, h[k], label="train"); a.plot(ep, h["val_" + k], label="validation")
        for x in st: a.axvline(x + .5, color="gray", ls="--", label="fine-tuning starts")
        a.set_title(t); a.set_xlabel("epoch"); a.legend(); a.grid(alpha=.3)
    plt.tight_layout(); plt.savefig(f"{OUT}/training_curves.png", dpi=130); plt.close()

# Confusion matrices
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
pc, rc, fc, sc = precision_recall_fscore_support(y_true, y_pred, zero_division=0)
order = np.argsort(fc)
fig, ax = plt.subplots(figsize=(11, 8)); y = np.arange(len(order)); w = .27
ax.barh(y - w, pc[order], w, label="precision"); ax.barh(y, rc[order], w, label="recall")
ax.barh(y + w, fc[order], w, label="F1")
ax.set_yticks(y); ax.set_yticklabels([short[i] for i in order], fontsize=8)
ax.set_xlim(0, 1); ax.legend(); ax.grid(axis="x", alpha=.3); ax.set_title("Per-class metrics (test set)")
plt.tight_layout(); plt.savefig(f"{OUT}/per_class_metrics.png", dpi=130); plt.close()

# Confidence histogram: correct vs wrong
conf = probs.max(1); ok = y_pred == y_true
fig, ax = plt.subplots(figsize=(7, 4.5))
ax.hist(conf[ok], bins=20, alpha=.7, label="correct"); ax.hist(conf[~ok], bins=20, alpha=.7, label="wrong")
ax.set_xlabel("max softmax confidence"); ax.set_ylabel("images"); ax.legend(); ax.set_title("Confidence distribution")
plt.tight_layout(); plt.savefig(f"{OUT}/confidence_hist.png", dpi=130); plt.close()
print("Reports written to", OUT)
