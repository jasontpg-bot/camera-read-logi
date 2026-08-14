"""Persist captured readings for downstream scripts."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import cv2

from .config import AppConfig
from .processor import ReadoutResult


class ReadingStorage:
  def __init__(self, config: AppConfig) -> None:
    self._config = config
    self._ensure_dirs()

  def _ensure_dirs(self) -> None:
    self._config.images_dir.mkdir(parents=True, exist_ok=True)
    self._config.readings_dir.mkdir(parents=True, exist_ok=True)

  def _timestamp_slug(self, when: datetime) -> str:
    return when.strftime("%Y%m%d_%H%M%S")

  def save_capture(
    self,
    result: ReadoutResult,
    status: str = "success",
    operator_note: Optional[str] = None,
  ) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    slug = self._timestamp_slug(now)

    image_name = f"{slug}.jpg"
    processed_name = f"{slug}_processed.jpg"
    image_path = self._config.images_dir / image_name
    processed_path = self._config.images_dir / processed_name
    record_path = self._config.readings_dir / f"{slug}.json"

    cv2.imwrite(str(image_path), result.source_image)
    cv2.imwrite(str(processed_path), result.processed_image)

    record: dict[str, Any] = {
      "timestamp": now.isoformat(),
      "reading": result.reading,
      "raw_ocr": result.raw_text,
      "confidence": round(result.confidence, 4),
      "needs_review": result.needs_review,
      "status": status,
      "operator_note": operator_note,
      "image_path": str(image_path),
      "processed_image_path": str(processed_path),
      "record_path": str(record_path),
    }

    with record_path.open("w", encoding="utf-8") as handle:
      json.dump(record, handle, indent=2)

    with self._config.latest_path.open("w", encoding="utf-8") as handle:
      json.dump(record, handle, indent=2)

    self._append_csv(record)
    return record

  def _append_csv(self, record: dict[str, Any]) -> None:
    csv_path = self._config.csv_path
    file_exists = csv_path.exists()

    fieldnames = [
      "timestamp",
      "reading",
      "raw_ocr",
      "confidence",
      "needs_review",
      "status",
      "operator_note",
      "image_path",
      "processed_image_path",
      "record_path",
    ]

    with csv_path.open("a", newline="", encoding="utf-8") as handle:
      writer = csv.DictWriter(handle, fieldnames=fieldnames)
      if not file_exists:
        writer.writeheader()
      writer.writerow({key: record.get(key) for key in fieldnames})
