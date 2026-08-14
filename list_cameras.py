"""List available camera indices (run on the operator PC to find the Logi camera)."""

from __future__ import annotations

import argparse

import cv2


def probe_cameras(max_index: int = 5) -> list[int]:
  found: list[int] = []
  for index in range(max_index):
    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    if cap.isOpened():
      ok, frame = cap.read()
      if ok and frame is not None:
        found.append(index)
    cap.release()
  return found


def main() -> int:
  parser = argparse.ArgumentParser(description="Probe USB camera indices on Windows.")
  parser.add_argument("--max", type=int, default=5, help="Highest index to probe")
  args = parser.parse_args()

  cameras = probe_cameras(args.max)
  if not cameras:
    print("No cameras detected. Check USB connection and drivers.")
    return 1

  print("Available camera indices:")
  for index in cameras:
    print(f"  index {index}")
  print("\nSet camera.index in config.yaml to the Logitech camera index.")
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
