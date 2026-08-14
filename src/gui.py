"""Operator GUI: one-button capture and optional manual correction."""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Optional

from PIL import Image, ImageTk

import cv2
import numpy as np

from .camera import CameraCapture, CameraError
from .config import AppConfig
from .processor import ReadoutProcessor, ReadoutResult
from .storage import ReadingStorage


class CaptureApp:
  def __init__(self, config: AppConfig) -> None:
    self.config = config
    self.camera = CameraCapture(config)
    self.processor = ReadoutProcessor(config)
    self.storage = ReadingStorage(config)

    self.root = tk.Tk()
    self.root.title(config.gui.window_title)
    self.root.geometry("720x560")
    self.root.minsize(640, 480)

    self._capture_busy = False
    self._preview_image: Optional[ImageTk.PhotoImage] = None
    self._last_result: Optional[ReadoutResult] = None

    self._build_ui()

  def _build_ui(self) -> None:
    header = ttk.Label(
      self.root,
      text="Point the camera at the digital readout, then capture.",
      font=("Segoe UI", 11),
    )
    header.pack(pady=(12, 8))

    self.status_var = tk.StringVar(value="Ready.")
    status = ttk.Label(self.root, textvariable=self.status_var, font=("Segoe UI", 10))
    status.pack(pady=4)

    self.reading_var = tk.StringVar(value="Last reading: —")
    reading_label = ttk.Label(
      self.root,
      textvariable=self.reading_var,
      font=("Segoe UI", 16, "bold"),
    )
    reading_label.pack(pady=8)

    preview_frame = ttk.LabelFrame(self.root, text="Last capture preview")
    preview_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)

    self.preview_label = ttk.Label(preview_frame)
    self.preview_label.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

    button_row = ttk.Frame(self.root)
    button_row.pack(pady=8)

    self.capture_btn = ttk.Button(
      button_row,
      text=self.config.gui.capture_button_text,
      command=self._on_capture_clicked,
      width=24,
    )
    self.capture_btn.pack(side=tk.LEFT, padx=6)

    ttk.Button(
      button_row,
      text="Manual entry",
      command=self._manual_entry,
      width=16,
    ).pack(side=tk.LEFT, padx=6)

    footer = ttk.Label(
      self.root,
      text=f"Data folder: {self.config.data_root}",
      font=("Segoe UI", 9),
    )
    footer.pack(pady=(4, 10))

  def _set_busy(self, busy: bool, message: str) -> None:
    self._capture_busy = busy
    self.capture_btn.config(state=tk.DISABLED if busy else tk.NORMAL)
    self.status_var.set(message)
    self.root.update_idletasks()

  def _show_preview(self, bgr_image: np.ndarray) -> None:
    rgb = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2RGB)
    pil = Image.fromarray(rgb)

    max_w, max_h = 640, 360
    pil.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)

    self._preview_image = ImageTk.PhotoImage(pil)
    self.preview_label.config(image=self._preview_image)

  def _on_capture_clicked(self) -> None:
    if self._capture_busy:
      return
    self._set_busy(True, "Activating camera and capturing…")
    threading.Thread(target=self._capture_worker, daemon=True).start()

  def _capture_worker(self) -> None:
    try:
      frame = self.camera.capture_frame()
      result = self.processor.process(frame)
      self._last_result = result

      def on_success() -> None:
        if self.config.gui.show_preview_on_capture:
          display = self.processor.apply_roi(frame)
          self._show_preview(display)

        if result.needs_review:
          self._set_busy(False, "Low confidence — verify or use Manual entry.")
          self._prompt_review(result)
        else:
          record = self.storage.save_capture(result, status="success")
          self.reading_var.set(f"Last reading: {record['reading']}")
          self._set_busy(False, "Reading saved.")

      self.root.after(0, on_success)
    except CameraError as exc:
      self.root.after(
        0,
        lambda: self._handle_error(str(exc)),
      )
    except Exception as exc:
      self.root.after(
        0,
        lambda: self._handle_error(f"Capture failed: {exc}"),
      )

  def _handle_error(self, message: str) -> None:
    self._set_busy(False, message)
    messagebox.showerror("Capture error", message)

  def _prompt_review(self, result: ReadoutResult) -> None:
    suggested = result.reading or result.raw_text
    corrected = self._ask_reading(
      title="Verify reading",
      prompt=(
        f"OCR confidence: {result.confidence:.0%}\n"
        f"Detected: {result.raw_text or 'nothing'}\n"
        "Enter the correct reading:"
      ),
      initial=suggested,
    )
    if corrected is None:
      self.status_var.set("Capture discarded.")
      return

    result.reading = corrected
    result.needs_review = False
    record = self.storage.save_capture(result, status="corrected")
    self.reading_var.set(f"Last reading: {record['reading']}")
    self.status_var.set("Corrected reading saved.")

  def _manual_entry(self) -> None:
    value = self._ask_reading(
      title="Manual entry",
      prompt="Enter the line-length reading from the display:",
      initial="",
    )
    if not value:
      return

    blank = np.zeros((120, 320, 3), dtype=np.uint8)
    result = ReadoutResult(
      reading=value,
      raw_text=value,
      confidence=1.0,
      needs_review=False,
      processed_image=blank,
      source_image=blank,
    )
    record = self.storage.save_capture(
      result,
      status="manual",
      operator_note="Entered manually by operator",
    )
    self.reading_var.set(f"Last reading: {record['reading']}")
    self.status_var.set("Manual reading saved.")

  def _ask_reading(
    self,
    title: str,
    prompt: str,
    initial: str,
  ) -> Optional[str]:
    dialog = tk.Toplevel(self.root)
    dialog.title(title)
    dialog.transient(self.root)
    dialog.grab_set()

    ttk.Label(dialog, text=prompt, wraplength=360).pack(padx=12, pady=(12, 6))

    entry = ttk.Entry(dialog, width=32)
    entry.pack(padx=12, pady=6)
    entry.insert(0, initial)
    entry.focus_set()

    outcome: dict[str, Optional[str]] = {"value": None}

    def submit() -> None:
      text = entry.get().strip()
      if text:
        outcome["value"] = text
      dialog.destroy()

    def cancel() -> None:
      dialog.destroy()

    row = ttk.Frame(dialog)
    row.pack(pady=10)
    ttk.Button(row, text="Save", command=submit).pack(side=tk.LEFT, padx=6)
    ttk.Button(row, text="Cancel", command=cancel).pack(side=tk.LEFT, padx=6)

    dialog.wait_window()
    return outcome["value"]

  def run(self) -> None:
    self.root.mainloop()
