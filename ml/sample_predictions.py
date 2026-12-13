"""Run the trained ensemble on a few unseen test images and save a picture of the results.
Usage: python ml/sample_predictions.py [images_per_class=1] [max_classes=12] [out=image/model-test-samples.png]
Writes the picture plus a text log next to it (same name, .txt)."""
import os, sys, json, glob
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ml"))
import common  # noqa: E402

per = int(sys.argv[1]) if len(sys.argv) > 1 else 1
maxc = int(sys.argv[2]) if len(sys.argv) > 2 else 12
out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "image", "model-test-samples.png")

members, names = common.load_ensemble()
classes = sorted(os.listdir(os.path.join(ROOT, "dataset", "test")))[:maxc]
rows, log = [], []
for c in classes:
    files = sorted(glob.glob(os.path.join(ROOT, "dataset", "test", c, "*.jpg")))
    step = max(1, len(files) // (per + 1))
    for f in files[step::step][:per]:
        img = Image.open(f).convert("RGB")
        p = common.predict_image(members, img)
        top = np.argsort(p)[::-1][:3]
        rows.append((img, c, [(names[i], float(p[i])) for i in top]))
        ok = names[top[0]] == c
        log.append(f"{'PASS' if ok else 'MISS'}  true={c} | predicted={names[top[0]]} ({p[top[0]]*100:.1f}%) | in top-3: {c in [names[i] for i in top]}")
        print(log[-1], flush=True)

cols = 4
n = len(rows)
fig, axes = plt.subplots((n + cols - 1) // cols, cols, figsize=(cols * 3.6, ((n + cols - 1) // cols) * 4.4))
axes = np.atleast_1d(axes).ravel()
short = lambda s: (s[:34] + "…") if len(s) > 35 else s
for ax, (img, true, top3) in zip(axes, rows):
    ax.imshow(img); ax.axis("off")
    ok = top3[0][0] == true
    ax.set_title(f"True: {short(true)}\nPred: {short(top3[0][0])}\n{top3[0][1]*100:.0f}%  {'correct' if ok else 'wrong'}",
                 fontsize=8, color="#0f766e" if ok else "#b91c1c")
for ax in axes[n:]:
    ax.axis("off")
fig.suptitle("Model test on unseen test images (hybrid ensemble)", fontsize=12)
fig.tight_layout()
fig.savefig(out, dpi=130)
open(os.path.splitext(out)[0] + ".txt", "w", encoding="utf-8").write("\n".join(log) + "\n")
print("saved", out)
