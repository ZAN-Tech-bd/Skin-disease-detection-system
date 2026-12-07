#!/usr/bin/env bash
# Creates .venv and installs everything (Linux / macOS / WSL / Git Bash)
set -e
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
echo
echo "Setup done. Next: .venv/bin/python scripts/prepare_dataset.py"
