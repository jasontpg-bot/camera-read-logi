"""Image preprocessing and OCR for digital and handwritten readouts."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Optional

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

    def _upscale(self, image: np.ndarray, min_dim: int = 160, factor: int = 3) -> np.ndarray:
        if min(image.shape[:2]) >= min_dim:
            return image
        return cv2.resize(
            image,
            (image.shape[1] * factor, image.shape[0] * factor),
            interpolation=cv2.INTER_CUBIC,
        )

    def _to_gray(self, image: np.ndarray) -> np.ndarray:
        if image.ndim == 2:
            return image
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    def _preprocess_seven_segment(self, cropped: np.ndarray) -> np.ndarray:
        """LED/LCD seven-segment style displays."""
        gray = self._to_gray(cropped)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        binary = cv2.adaptiveThreshold(
            enhanced,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            31,
            8,
        )
        return self._upscale(binary, min_dim=120, factor=2)

    def _preprocess_handwritten(self, cropped: np.ndarray) -> np.ndarray:
        """Marker or pen digits on paper (camera noise, uneven lighting)."""
        gray = self._to_gray(cropped)
        smooth = cv2.bilateralFilter(gray, 9, 75, 75)
        smooth = cv2.GaussianBlur(smooth, (3, 3), 0)

        _, binary = cv2.threshold(smooth, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        # Dark digits on light paper: ensure foreground is dark after threshold.
        if np.mean(binary) < 127:
            binary = cv2.bitwise_not(binary)

        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=1)

        return self._upscale(binary, min_dim=160, factor=3)

    def _preprocess_grayscale(self, cropped: np.ndarray) -> np.ndarray:
        """Natural grayscale — often best for handwritten digits without binarization artifacts."""
        gray = self._to_gray(cropped)
        smooth = cv2.bilateralFilter(gray, 9, 75, 75)
        clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
        enhanced = clahe.apply(smooth)
        return self._upscale(enhanced, min_dim=160, factor=3)

    def _pipelines_for_display_type(self) -> list[tuple[str, Callable[[np.ndarray], np.ndarray]]]:
        mode = self._config.ocr.display_type
        pipelines: list[tuple[str, callable]] = []

        if mode in ("seven_segment", "auto"):
            pipelines.append(("seven_segment", self._preprocess_seven_segment))
        if mode in ("handwritten", "auto"):
            pipelines.append(("handwritten", self._preprocess_handwritten))
            pipelines.append(("grayscale", self._preprocess_grayscale))
        if mode == "seven_segment":
            pipelines = [("seven_segment", self._preprocess_seven_segment)]

        return pipelines

    def preprocess(self, image: np.ndarray) -> np.ndarray:
        """Return the first pipeline image (for preview); full OCR uses all pipelines."""
        cropped = self.apply_roi(image)
        pipelines = self._pipelines_for_display_type()
        return pipelines[0][1](cropped)

    def _build_allowed_pattern(self) -> re.Pattern[str]:
        chars = self._config.ocr.allowed_chars
        return re.compile(f"^[{chars}]+$")

    def _extract_numeric(self, text: str) -> Optional[str]:
        allowed = self._config.ocr.allowed_chars
        pattern = f"[{allowed}]+"
        matches = re.findall(pattern, text)
        if not matches:
            return None

        candidate = max(matches, key=len)
        candidate = candidate.strip(".")

        if self._build_allowed_pattern().fullmatch(candidate):
            return candidate

        stripped = re.sub(f"[^{allowed}]", "", text)
        if stripped and self._build_allowed_pattern().fullmatch(stripped):
            return stripped
        return None

    def _ocr_image(self, processed: np.ndarray) -> tuple[str, float, str]:
        reader = self._get_reader()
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
        return reading, confidence, raw_text

    def process(self, image: np.ndarray) -> ReadoutResult:
        cropped = self.apply_roi(image)
        pipelines = self._pipelines_for_display_type()

        best_reading = ""
        best_confidence = 0.0
        best_raw = ""
        best_processed = pipelines[0][1](cropped)

        for _name, pipeline in pipelines:
            processed = pipeline(cropped)
            reading, confidence, raw_text = self._ocr_image(processed)

            if reading and confidence >= best_confidence:
                best_reading = reading
                best_confidence = confidence
                best_raw = raw_text
                best_processed = processed
            elif not best_reading and confidence > best_confidence:
                best_confidence = confidence
                best_raw = raw_text
                best_processed = processed

        needs_review = (
            not best_reading
            or best_confidence < self._config.ocr.min_confidence
        )

        if best_reading and self._config.ocr.unit_suffix:
            best_reading = f"{best_reading}{self._config.ocr.unit_suffix}"

        return ReadoutResult(
            reading=best_reading,
            raw_text=best_raw,
            confidence=best_confidence,
            needs_review=needs_review,
            processed_image=best_processed,
            source_image=image,
        )
