@echo off
REM Creates .venv and installs everything (Windows)
python -m venv .venv || (echo Python 3.10-3.12 is required & exit /b 1)
.venv\Scripts\python.exe -m pip install --upgrade pip
REM NVIDIA GPU found -> install the CUDA build of PyTorch (much faster training); otherwise CPU build
nvidia-smi >nul 2>&1 && (
  echo NVIDIA GPU detected - installing CUDA PyTorch
  .venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
)
.venv\Scripts\python.exe -m pip install -r requirements.txt
echo.
echo Setup done. Next: .venv\Scripts\python.exe scripts\prepare_dataset.py
