@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv_gimbal" (
  echo Creating virtual environment...
  python -m venv .venv_gimbal
)

call .venv_gimbal\Scripts\activate.bat
pip install -q -r gimbal_walks\requirements.txt
streamlit run gimbal_walks\app.py
