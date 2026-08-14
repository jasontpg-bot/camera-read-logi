"""Main entry point for the line-length readout capture application."""

from __future__ import annotations

import argparse
import sys

from .config import load_config
from .gui import CaptureApp


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(
    description="Capture line-length readings from a digital display via USB camera."
  )
  parser.add_argument(
    "--config",
    help="Path to config.yaml (default: project config.yaml)",
  )
  args = parser.parse_args(argv)

  config = load_config(args.config) if args.config else load_config()
  app = CaptureApp(config)
  app.run()
  return 0


if __name__ == "__main__":
  sys.exit(main())
