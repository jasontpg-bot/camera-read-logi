@echo off
setlocal
cd /d "%~dp0"
call .venv\Scripts\activate.bat 2>nul
if not exist ".venv\Scripts\python.exe" (
  echo Run run.bat first to set up the environment.
  pause
  exit /b 1
)
if "%~1"=="" (
  echo Usage: test_image.bat path\to\photo.jpg
  pause
  exit /b 1
)
python test_image.py "%~1" --save-processed data\images\test_processed.jpg
pause
