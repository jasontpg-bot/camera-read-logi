"""Interactive ROI calibration: select the digital readout region on a live preview."""

from __future__ import annotations

import argparse
import sys
import tkinter as tk
from tkinter import messagebox, ttk

import cv2
from PIL import Image, ImageTk

from src.config import load_config, save_roi_to_config
from src.camera import CameraCapture, CameraError


class RoiCalibrator:
  def __init__(self, config_path: str | None = None) -> None:
    self.config = load_config(config_path)
    self.camera = CameraCapture(self.config)

    self.root = tk.Tk()
    self.root.title("Calibrate readout region (ROI)")
    self.root.geometry("900x640")

    self._frame = None
    self._display_scale = 1.0
    self._photo: ImageTk.PhotoImage | None = None
    self._start: tuple[int, int] | None = None
    self._rect_id: int | None = None
    self._roi: list[int] | None = None

    self._build_ui()
    self._start_preview()

  def _build_ui(self) -> None:
    ttk.Label(
      self.root,
      text="Drag a box around the digital readout digits, then click Save ROI.",
      font=("Segoe UI", 11),
    ).pack(pady=8)

    self.canvas = tk.Canvas(self.root, bg="#222", highlightthickness=0)
    self.canvas.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)
    self.canvas.bind("<ButtonPress-1>", self._on_press)
    self.canvas.bind("<B1-Motion>", self._on_drag)
    self.canvas.bind("<ButtonRelease-1>", self._on_release)

    row = ttk.Frame(self.root)
    row.pack(pady=8)
    ttk.Button(row, text="Save ROI", command=self._save).pack(side=tk.LEFT, padx=6)
    ttk.Button(row, text="Clear", command=self._clear).pack(side=tk.LEFT, padx=6)
    ttk.Button(row, text="Close", command=self.root.destroy).pack(side=tk.LEFT, padx=6)

    self.status = ttk.Label(self.root, text="Loading camera…")
    self.status.pack(pady=4)

  def _start_preview(self) -> None:
    self._stop = False

    def loop() -> None:
      try:
        self.camera.preview_loop(
          on_frame=self._on_frame,
          stop_flag=lambda: self._stop,
        )
      except CameraError as exc:
        self.root.after(0, lambda: messagebox.showerror("Camera error", str(exc)))

    import threading

    threading.Thread(target=loop, daemon=True).start()
    self.root.after(100, self._tick)

  def _tick(self) -> None:
    if self._frame is not None:
      self._draw_frame()
    if not self._stop:
      self.root.after(33, self._tick)

  def _on_frame(self, frame) -> None:
    self._frame = frame.copy()

  def _draw_frame(self) -> None:
    rgb = cv2.cvtColor(self._frame, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    max_w, max_h = 860, 480
    scale = min(max_w / w, max_h / h, 1.0)
    self._display_scale = scale

    if scale < 1.0:
      new_w, new_h = int(w * scale), int(h * scale)
      rgb = cv2.resize(rgb, (new_w, new_h), interpolation=cv2.INTER_AREA)

    from PIL import Image

    pil = Image.fromarray(rgb)
    self._photo = ImageTk.PhotoImage(pil)
    self.canvas.config(width=pil.width, height=pil.height)
    self.canvas.delete("all")
    self.canvas.create_image(0, 0, anchor=tk.NW, image=self._photo)

    if self._roi:
      x, y, rw, rh = self._roi
      sx, sy, sw, sh = self._scale_roi(x, y, rw, rh)
      self._rect_id = self.canvas.create_rectangle(
        sx, sy, sx + sw, sy + sh, outline="#00ff88", width=2
      )

  def _scale_roi(self, x, y, w, h) -> tuple[int, int, int, int]:
    s = self._display_scale
    return int(x * s), int(y * s), int(w * s), int(h * s)

  def _to_image_coords(self, cx: int, cy: int) -> tuple[int, int]:
    s = self._display_scale
    if s <= 0:
      return cx, cy
    return int(cx / s), int(cy / s)

  def _on_press(self, event) -> None:
    self._start = (event.x, event.y)
    if self._rect_id:
      self.canvas.delete(self._rect_id)

  def _on_drag(self, event) -> None:
    if not self._start:
      return
    x0, y0 = self._start
    self._rect_id = self.canvas.create_rectangle(
      x0, y0, event.x, event.y, outline="#00ff88", width=2
    )

  def _on_release(self, event) -> None:
    if not self._start:
      return
    x0, y0 = self._start
    x1, y1 = event.x, event.y
    self._start = None

    ix0, iy0 = self._to_image_coords(min(x0, x1), min(y0, y1))
    ix1, iy1 = self._to_image_coords(max(x0, x1), max(y0, y1))
    w, h = ix1 - ix0, iy1 - iy0
    if w < 10 or h < 10:
      self.status.config(text="ROI too small — drag a larger box.")
      return

    self._roi = [ix0, iy0, w, h]
    self.status.config(text=f"ROI set: {self._roi}")

  def _clear(self) -> None:
    self._roi = None
    self.canvas.delete("all")
    if self._photo:
      self.canvas.create_image(0, 0, anchor=tk.NW, image=self._photo)
    self.status.config(text="ROI cleared.")

  def _save(self) -> None:
    if not self._roi:
      messagebox.warning("No ROI", "Draw a box around the readout first.")
      return
    save_roi_to_config(self._roi, self.config.config_path)
    messagebox.showinfo("Saved", f"ROI saved to {self.config.config_path}")
    self._stop = True
    self.root.destroy()

  def run(self) -> None:
    self.root.mainloop()


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description="Calibrate readout ROI on camera preview.")
  parser.add_argument("--config", help="Path to config.yaml")
  args = parser.parse_args(argv)

  app = RoiCalibrator(args.config)
  app.run()
  return 0


if __name__ == "__main__":
  sys.exit(main())
