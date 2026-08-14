@echo off
setlocal
cd /d "%~dp0"
call .venv\Scripts\activate.bat 2>nul
if not exist ".venv\Scripts\python.exe" (
  echo Run run.bat first to set up the environment.
  pause
  exit /b 1
)
python calibrate_roi.py
pause
