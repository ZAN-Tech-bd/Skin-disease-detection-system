"""Train all four members of the hybrid ensemble one after another.
Skips a model whose models/<name>.pt already exists (delete the file to retrain it).
Usage: python train_all.py [--epochs-scale 1.0]   (e.g. 0.2 for a quick test run)"""
import argparse, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)

MODELS = [  # (name, timm architecture, image size, batch size, epochs)
    ("convnext_tiny",    "convnext_tiny.fb_in22k_ft_in1k",           224, 32, 30),
    ("swin_small",       "swin_small_patch4_window7_224.ms_in22k_ft_in1k", 224, 32, 25),
    ("efficientnetv2_s", "tf_efficientnetv2_s.in21k_ft_in1k",         288, 24, 25),
    ("swin_base",        "swin_base_patch4_window7_224.ms_in22k_ft_in1k", 224, 24, 25),
]

ap = argparse.ArgumentParser()
ap.add_argument("--epochs-scale", type=float, default=1.0)
scale = ap.parse_args().epochs_scale
env = dict(os.environ, PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True", HF_HUB_DISABLE_SYMLINKS_WARNING="1")

for name, arch, size, batch, epochs in MODELS:
    if os.path.exists(os.path.join(ROOT, "models", name + ".pt")):
        print(f"[skip] {name} already trained"); continue
    for b in (batch, max(4, batch // 2)):   # retry with half batch if the GPU runs out of memory
        cmd = [sys.executable, "-u", os.path.join(HERE, "train.py"), "--arch", arch, "--name", name, "--size", str(size),
               "--batch", str(b), "--epochs", str(max(1, round(epochs * scale)))]
        print("\n>>>", " ".join(cmd), flush=True)
        if subprocess.call(cmd, env=env) == 0:
            break
    else:
        sys.exit(f"training {name} failed")
print("\nAll models trained. Now run: python evaluate.py")
