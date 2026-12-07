#!/usr/bin/env bash
# Creates .venv and installs everything (Linux / macOS / WSL / Git Bash)
set -e
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
# NVIDIA GPU found -> CUDA build of PyTorch (much faster training); otherwise default build
if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi >/dev/null 2>&1; then
  echo "NVIDIA GPU detected - installing CUDA PyTorch"
  .venv/bin/python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
fi
.venv/bin/python -m pip install -r requirements.txt
echo
echo "Setup done. Next: .venv/bin/python scripts/prepare_dataset.py"
