"""USB webcam capture (Logitech and other UVC cameras)."""

from __future__ import annotations

import time
from typing import Callable, Optional

import cv2
import numpy as np

from .config import AppConfig


class CameraError(RuntimeError):
    """Raised when the camera cannot be opened or returns no frame."""


class CameraCapture:
  def __init__(self, config: AppConfig) -> None:
    self._config = config

  def capture_frame(self) -> np.ndarray:
    """Open the camera, warm up, and return a single BGR frame."""
    cam_cfg = self._config.camera
    cap = cv2.VideoCapture(cam_cfg.index, cv2.CAP_DSHOW)

    if not cap.isOpened():
      cap.release()
      raise CameraError(
        f"Could not open camera index {cam_cfg.index}. "
        "Check that the Logitech camera is connected and not in use by another app."
      )

    if cam_cfg.width:
      cap.set(cv2.CAP_PROP_FRAME_WIDTH, cam_cfg.width)
    if cam_cfg.height:
      cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cam_cfg.height)

    try:
      for _ in range(cam_cfg.warmup_frames):
        cap.read()
        time.sleep(0.05)

      settle = self._config.capture.settle_seconds
      if settle > 0:
        time.sleep(settle)

      ok, frame = cap.read()
      if not ok or frame is None:
        raise CameraError("Camera returned an empty frame.")

      return frame
    finally:
      cap.release()

  def preview_loop(
    self,
    on_frame: Optional[Callable] = None,
    stop_flag: Optional[Callable[[], bool]] = None,
  ) -> None:
    """Stream preview frames until stop_flag() returns True."""
    cam_cfg = self._config.camera
    cap = cv2.VideoCapture(cam_cfg.index, cv2.CAP_DSHOW)

    if not cap.isOpened():
      cap.release()
      raise CameraError(f"Could not open camera index {cam_cfg.index}.")

    if cam_cfg.width:
      cap.set(cv2.CAP_PROP_FRAME_WIDTH, cam_cfg.width)
    if cam_cfg.height:
      cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cam_cfg.height)

    try:
      while True:
        if stop_flag and stop_flag():
          break
        ok, frame = cap.read()
        if not ok or frame is None:
          continue
        if on_frame:
          on_frame(frame)
        time.sleep(0.03)
    finally:
      cap.release()
