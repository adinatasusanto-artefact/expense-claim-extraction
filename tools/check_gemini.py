"""Live check of the Gemini setup: sends one sample receipt and prints the fields.

Run from the repo root with `make check-gemini`. Exit code 0 means the key,
the model name and the endpoint work.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import vision  # noqa: E402

sample = Path(__file__).resolve().parent.parent / "samples" / "receipt-01-cafe-myr.png"
cfg = vision.settings()
print(f"model: {cfg['model']}\nendpoint: {cfg['base_url']}\nkey set: {bool(cfg['api_key'])}")
try:
    result = vision.extract_receipt_images([("image/png", sample.read_bytes())])
except vision.ExtractionError as exc:
    print(f"FAILED: {exc}")
    sys.exit(1)
print(f"OK: {result.as_dict()}")
