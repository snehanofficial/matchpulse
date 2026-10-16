#!/usr/bin/env python3
"""
Download the Roboflow Sports football model weights into data/models/.
Run from repo root:
    python scripts/download_models.py

Weights & sample videos are from Roboflow Sports:
https://github.com/roboflow/sports/tree/main/examples/soccer
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT_DIR / "data" / "models"
SAMPLES_DIR = ROOT_DIR / "data" / "samples"

MODELS = {
    "football-player-detection.pt": "https://drive.google.com/uc?id=17PXFNlx-jI7VjVo_vQnB1sONjRyvoB-q",
    "football-ball-detection.pt": "https://drive.google.com/uc?id=1isw4wx-MK9h9LMr36VvIWlJD6ppUvw7V",
}

SAMPLE_VIDEOS = {
    "08fd33_0.mp4": "https://drive.google.com/uc?id=1OG8K6wqUw9t7lp9ms1M48DxRhwTYciK-",
}


def download_file(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 10_000:
        print(f"✓ {dest.name} already exists ({dest.stat().st_size / 1e6:.1f} MB)")
        return
    print(f"↓ Downloading {dest.name} …")
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["uvx", "gdown", "-O", str(dest), url]
    subprocess.check_call(cmd)
    print(f"✓ Saved {dest.name} ({dest.stat().st_size / 1e6:.1f} MB)")


def main():
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    print("--- Downloading Model Weights ---")
    for name, url in MODELS.items():
        download_file(url, MODELS_DIR / name)

    print("\n--- Downloading Sample Football Video ---")
    for name, url in SAMPLE_VIDEOS.items():
        download_file(url, SAMPLES_DIR / name)

    print("\nAll assets ready!")


if __name__ == "__main__":
    main()

