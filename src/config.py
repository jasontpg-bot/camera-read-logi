"""Load and validate application configuration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.yaml"


@dataclass
class CameraConfig:
    index: int = 0
    width: Optional[int] = 1920
    height: Optional[int] = 1080
    warmup_frames: int = 5


@dataclass
class CaptureConfig:
    roi: Optional[list[int]] = None
    settle_seconds: float = 0.3
    # Isolate the largest ink blob (main digit) inside the ROI; ignores faint lines and tape.
    auto_crop_digit: bool = True


@dataclass
class OcrConfig:
    min_confidence: float = 0.4
    allowed_chars: str = "0-9."
    unit_suffix: str = ""
    # handwritten = marker/pen on paper; seven_segment = LED/LCD; auto = try all pipelines
    display_type: str = "auto"


@dataclass
class StorageConfig:
    data_dir: str = "data"
    latest_file: str = "latest_reading.json"
    csv_file: str = "readings.csv"


@dataclass
class GuiConfig:
    window_title: str = "Line Length Readout Capture"
    capture_button_text: str = "Capture Reading"
    show_preview_on_capture: bool = True


@dataclass
class AppConfig:
    camera: CameraConfig
    capture: CaptureConfig
    ocr: OcrConfig
    storage: StorageConfig
    gui: GuiConfig
    config_path: Path

    @property
    def data_root(self) -> Path:
        path = Path(self.storage.data_dir)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path

    @property
    def images_dir(self) -> Path:
        return self.data_root / "images"

    @property
    def readings_dir(self) -> Path:
        return self.data_root / "readings"

    @property
    def latest_path(self) -> Path:
        return self.readings_dir / self.storage.latest_file

    @property
    def csv_path(self) -> Path:
        return self.readings_dir / self.storage.csv_file


def _section(data: dict[str, Any], name: str) -> dict[str, Any]:
    value = data.get(name, {})
    return value if isinstance(value, dict) else {}


def load_config(path: Optional[Path] = None) -> AppConfig:
    config_path = path or DEFAULT_CONFIG_PATH
    with config_path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle) or {}

    camera_raw = _section(raw, "camera")
    capture_raw = _section(raw, "capture")
    ocr_raw = _section(raw, "ocr")
    storage_raw = _section(raw, "storage")
    gui_raw = _section(raw, "gui")

    roi = capture_raw.get("roi")
    if roi is not None and len(roi) != 4:
        raise ValueError("capture.roi must be [x, y, width, height] or null")

    return AppConfig(
        camera=CameraConfig(
            index=int(camera_raw.get("index", 0)),
            width=camera_raw.get("width"),
            height=camera_raw.get("height"),
            warmup_frames=int(camera_raw.get("warmup_frames", 5)),
        ),
        capture=CaptureConfig(
            roi=roi,
            settle_seconds=float(capture_raw.get("settle_seconds", 0.3)),
            auto_crop_digit=bool(capture_raw.get("auto_crop_digit", True)),
        ),
        ocr=OcrConfig(
            min_confidence=float(ocr_raw.get("min_confidence", 0.4)),
            allowed_chars=str(ocr_raw.get("allowed_chars", "0-9.")),
            unit_suffix=str(ocr_raw.get("unit_suffix", "")),
            display_type=str(ocr_raw.get("display_type", "auto")),
        ),
        storage=StorageConfig(
            data_dir=str(storage_raw.get("data_dir", "data")),
            latest_file=str(storage_raw.get("latest_file", "latest_reading.json")),
            csv_file=str(storage_raw.get("csv_file", "readings.csv")),
        ),
        gui=GuiConfig(
            window_title=str(gui_raw.get("window_title", "Line Length Readout Capture")),
            capture_button_text=str(
                gui_raw.get("capture_button_text", "Capture Reading")
            ),
            show_preview_on_capture=bool(
                gui_raw.get("show_preview_on_capture", True)
            ),
        ),
        config_path=config_path,
    )


def save_roi_to_config(roi: list[int], path: Optional[Path] = None) -> None:
    """Persist ROI coordinates back to config.yaml."""
    config_path = path or DEFAULT_CONFIG_PATH
    with config_path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle) or {}

    capture_raw = _section(raw, "capture")
    capture_raw["roi"] = roi
    raw["capture"] = capture_raw

    with config_path.open("w", encoding="utf-8") as handle:
        yaml.dump(raw, handle, default_flow_style=False, sort_keys=False)
