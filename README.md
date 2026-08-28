# Line Length Readout Capture

Windows desktop app for operators to capture line-length readings from a **digital display** using a **Logitech (or any USB) camera**, instead of writing values down by hand.

Click **Capture Reading** → the script opens the camera, takes a photo, reads the digits with OCR, and saves the result locally for your other scripts to pick up.

## What it does

1. Activates the configured USB camera (Logitech webcams work as standard UVC devices).
2. Captures a still image of the digital readout.
3. Crops to a configured region (ROI), enhances the image, and runs OCR tuned for numeric displays.
4. Saves:
   - `data/readings/latest_reading.json` — single file your process can poll
   - `data/readings/readings.csv` — append-only log of all captures
   - `data/readings/YYYYMMDD_HHMMSS.json` — per-capture record
   - `data/images/` — source and processed images for audit/debug

## Requirements

- Windows 10 or 11
- Python 3.10+ ([python.org](https://www.python.org/downloads/)) — check **“Add Python to PATH”** during install
- Logitech camera connected via USB
- Camera mounted so the digital readout is clearly visible and stable

## Quick start (operator PC)

1. Copy this folder to the PC (e.g. `C:\LineLengthCapture`).
2. Double-click **`run.bat`** (first run installs dependencies and downloads OCR models; may take a few minutes).
3. Use **`list_cameras.bat`** if needed to find the correct camera index, then set `camera.index` in `config.yaml`.
4. Run **`calibrate_roi.bat`** once: drag a box around **only the digits** on the display, then **Save ROI**.
5. Run **`run.bat`** again and click **Capture Reading**.

If OCR confidence is low, the app prompts for verification or you can use **Manual entry** as a fallback.

## Configuration (`config.yaml`)

| Setting | Purpose |
|--------|---------|
| `camera.index` | USB camera index (0 = first camera) |
| `camera.width` / `height` | Capture resolution |
| `capture.roi` | `[x, y, width, height]` crop around the display (set via calibrate tool) |
| `capture.auto_crop_digit` | Crop to largest ink blob inside ROI (ignores faint lines and tape) |
| `ocr.min_confidence` | Below this, operator is asked to verify |
| `ocr.allowed_chars` | Characters OCR may return (default: digits and decimal point) |
| `ocr.display_type` | `handwritten`, `seven_segment`, or `auto` (see below) |
| `storage.data_dir` | Where images and readings are stored |

### Display types (`ocr.display_type`)

| Value | Use when |
|-------|----------|
| `handwritten` | Marker or pen digits on paper/sign (like a test label taped to equipment) |
| `seven_segment` | LED or LCD numeric display panels |
| `auto` | Unknown — runs all pipelines and picks the best confidence |

Default is `handwritten` for marker-on-paper setups. Switch to `seven_segment` when you move to a real digital readout panel.

## Output format (`latest_reading.json`)

```json
{
  "timestamp": "2026-08-14T15:30:00.123456+00:00",
  "reading": "12.45",
  "raw_ocr": "12.45",
  "confidence": 0.92,
  "needs_review": false,
  "status": "success",
  "image_path": "C:\\LineLengthCapture\\data\\images\\20260814_153000.jpg",
  "processed_image_path": "...",
  "record_path": "..."
}
```

Downstream scripts can read `data/readings/latest_reading.json` or parse `data/readings/readings.csv`. See `examples/read_latest_reading.py`.

## Tips for reliable OCR

- Mount the camera fixed; avoid glare and reflections on the display.
- Calibrate ROI tightly around the **main digits only** — exclude tape, labels, faint handwriting above the number, and background patterns.
- Use consistent lighting; let auto-exposure settle (increase `camera.warmup_frames` if needed).
- If the display uses unusual characters, adjust `ocr.allowed_chars`.
- For marker-on-paper (handwritten digits), keep `ocr.display_type: handwritten` and crop ROI to just the large number.
- Test without the camera: save a photo from the PC and run `test_image.bat path\to\photo.jpg` to tune ROI and display type.

## Manual commands

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python list_cameras.py
python calibrate_roi.py
python -m src.main
```

## Project layout

```
├── run.bat                 # Operator launcher
├── calibrate_roi.bat       # ROI setup
├── list_cameras.bat        # Find camera index
├── test_image.bat          # OCR test on a saved photo
├── config.yaml             # Settings
├── requirements.txt
├── calibrate_roi.py
├── list_cameras.py
├── src/
│   ├── main.py             # Entry point
│   ├── gui.py              # One-button UI
│   ├── camera.py           # Webcam capture
│   ├── processor.py        # OCR pipeline
│   ├── storage.py          # JSON/CSV storage
│   └── config.py
├── examples/
│   └── read_latest_reading.py
└── data/                   # Created at runtime (not in git)
```

## Gimbal Walk Tracker

Separate web app for floor leaders to log **gimbal walks** (area visits), capture interaction notes, and review weekly compliance and visit analytics.

### Features

- **Log visits** — select leader, area, date, and notes about the interaction
- **Weekly target** — configurable 3–4 visits per week with compliance status per leader
- **Dashboard slides**
  - Visits per week (bar chart)
  - Total visits per area (bar chart)
  - Weekly compliance table by leader
- **Manage areas and leaders** — add floor areas and leader names in the UI or via `gimbal_walks/config.yaml`

### Quick start

```bat
run_gimbal_walks.bat
```

On Linux/macOS:

```bash
./run_gimbal_walks.sh
```

The app opens in your browser (default Streamlit port 8501).

### Configuration (`gimbal_walks/config.yaml`)

| Setting | Purpose |
|--------|---------|
| `weekly_target.min` / `max` | Required visits per leader per week |
| `areas` | Initial list of floor areas (editable in app) |
| `leaders` | Initial list of leaders (editable in app) |
| `storage.data_dir` | Where the SQLite database is stored |

Visit data is stored in `gimbal_walks/data/visits.db`.
