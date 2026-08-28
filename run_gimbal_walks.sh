#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if python3 -m venv .venv_gimbal 2>/dev/null; then
  source .venv_gimbal/bin/activate
else
  echo "python3-venv unavailable; using system/user Python packages."
fi

pip install -q -r gimbal_walks/requirements.txt
python3 -m streamlit run gimbal_walks/app.py
