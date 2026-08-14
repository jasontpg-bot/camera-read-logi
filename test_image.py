"""Test OCR on a saved camera image (no webcam required)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2

from src.config import load_config
from src.processor import ReadoutProcessor


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the readout OCR pipeline on a saved image file."
    )
    parser.add_argument("image", type=Path, help="Path to a JPG/PNG from the camera")
    parser.add_argument("--config", help="Path to config.yaml")
    parser.add_argument(
        "--save-processed",
        type=Path,
        help="Write the processed (OCR input) image to this path",
    )
    args = parser.parse_args(argv)

    if not args.image.exists():
        print(f"File not found: {args.image}")
        return 1

    config = load_config(args.config) if args.config else load_config()
    processor = ReadoutProcessor(config)

    image = cv2.imread(str(args.image))
    if image is None:
        print(f"Could not read image: {args.image}")
        return 1

    result = processor.process(image)

    print(f"Reading:     {result.reading or '(none)'}")
    print(f"Raw OCR:     {result.raw_text or '(none)'}")
    print(f"Confidence:  {result.confidence:.0%}")
    print(f"Needs review: {result.needs_review}")
    print(f"Display type: {config.ocr.display_type}")
    if config.capture.roi:
        print(f"ROI:         {config.capture.roi}")

    if args.save_processed:
        cv2.imwrite(str(args.save_processed), result.processed_image)
        print(f"Processed image saved to {args.save_processed}")

    return 0 if result.reading else 1


if __name__ == "__main__":
    raise SystemExit(main())
