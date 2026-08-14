"""
Example downstream script: read the latest captured line-length reading.

Your process script can poll `data/readings/latest_reading.json` or tail
`data/readings/readings.csv` instead of calling this module directly.
"""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
LATEST_READING = PROJECT_ROOT / "data" / "readings" / "latest_reading.json"


def get_latest_reading() -> dict | None:
  if not LATEST_READING.exists():
    return None
  with LATEST_READING.open(encoding="utf-8") as handle:
    return json.load(handle)


def main() -> int:
  record = get_latest_reading()
  if not record:
    print("No readings captured yet.")
    return 1
  print(f"Reading: {record.get('reading')}")
  print(f"Timestamp: {record.get('timestamp')}")
  print(f"Confidence: {record.get('confidence')}")
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
