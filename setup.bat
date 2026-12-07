@echo off
REM Creates .venv and installs everything (Windows)
python -m venv .venv || (echo Python 3.10-3.12 is required & exit /b 1)
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
echo.
echo Setup done. Next: .venv\Scripts\python.exe scripts\prepare_dataset.py
