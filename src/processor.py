"""Image preprocessing and OCR for digital readout displays."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

from .config import AppConfig


@dataclass
class ReadoutResult:
  reading: str
  raw_text: str
  confidence: float
  needs_review: bool
  processed_image: np.ndarray
  source_image: np.ndarray


class ReadoutProcessor:
  def __init__(self, config: AppConfig) -> None:
    self._config = config
    self._reader = None

  def _get_reader(self):
    if self._reader is None:
      import easyocr

      # gpu=False for broad Windows PC compatibility without CUDA setup.
      self._reader = easyocr.Reader(["en"], gpu=False, verbose=False)
    return self._reader

  def apply_roi(self, image: np.ndarray) -> np.ndarray:
    roi = self._config.capture.roi
    if not roi:
      return image

    x, y, w, h = roi
    height, width = image.shape[:2]
    x = max(0, min(x, width - 1))
    y = max(0, min(y, height - 1))
    w = max(1, min(w, width - x))
    h = max(1, min(h, height - y))
    return image[y : y + h, x : x + w]

  def preprocess(self, image: np.ndarray) -> np.ndarray:
    """Enhance contrast for LED/LCD seven-segment style displays."""
    cropped = self.apply_roi(image)
    gray = cv2.cvtColor(cropped, cv2.COLOR_BGR2GRAY)

    # CLAHE helps with uneven lighting on the display bezel.
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)

    # Adaptive threshold handles bright digits on dark backgrounds and vice versa.
    binary = cv2.adaptiveThreshold(
      enhanced,
      255,
      cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
      cv2.THRESH_BINARY,
      31,
      8,
    )

  # Upscale small ROIs so OCR has enough pixels per digit.
    scale = 2 if min(binary.shape[:2]) < 120 else 1
    if scale > 1:
      binary = cv2.resize(
        binary,
        (binary.shape[1] * scale, binary.shape[0] * scale),
        interpolation=cv2.INTER_CUBIC,
      )

    return binary

  def _build_allowed_pattern(self) -> re.Pattern[str]:
    chars = self._config.ocr.allowed_chars
    return re.compile(f"^[{chars}]+$")

  def _extract_numeric(self, text: str) -> Optional[str]:
    allowed = self._config.ocr.allowed_chars
    pattern = f"[{allowed}]+"
    matches = re.findall(pattern, text)
    if not matches:
      return None

    # Prefer the longest numeric-looking token (e.g. "12.45" from "12.45 m").
    candidate = max(matches, key=len)
    candidate = candidate.strip(".")

    suffix = self._config.ocr.unit_suffix
    if suffix and not candidate.endswith(suffix):
      # Store digits only; suffix applied at storage time if configured.
      pass

    if self._build_allowed_pattern().fullmatch(candidate):
      return candidate

    # Fallback: strip everything except allowed characters.
    stripped = re.sub(f"[^{allowed}]", "", text)
    if stripped and self._build_allowed_pattern().fullmatch(stripped):
      return stripped
    return None

  def process(self, image: np.ndarray) -> ReadoutResult:
    processed = self.preprocess(image)
    reader = self._get_reader()

    # allowlist speeds OCR and reduces false letters on digit displays.
    allowlist = self._config.ocr.allowed_chars
    results = reader.readtext(processed, allowlist=allowlist, detail=1)

    raw_parts: list[str] = []
    confidences: list[float] = []
    for _bbox, text, conf in results:
      cleaned = text.strip()
      if cleaned:
        raw_parts.append(cleaned)
        confidences.append(float(conf))

    raw_text = " ".join(raw_parts)
    confidence = max(confidences) if confidences else 0.0
    reading = self._extract_numeric(raw_text) or ""

    needs_review = (
      not reading
      or confidence < self._config.ocr.min_confidence
    )

    if reading and self._config.ocr.unit_suffix:
      reading = f"{reading}{self._config.ocr.unit_suffix}"

    return ReadoutResult(
      reading=reading,
      raw_text=raw_text,
      confidence=confidence,
      needs_review=needs_review,
      processed_image=processed,
      source_image=image,
    )
