"""
Integration test: real model inference on actual football video.

SKIP CONDITIONS (any of the following will skip all tests in this file):
  - Model weights not present in MODELS_DIR
  - GPU (CUDA) not available
  - No football video found at FOOTBALL_VIDEO_PATH

Run manually when weights have been downloaded:
    FOOTBALL_VIDEO_PATH=/path/to/clip.mp4 uv run pytest tests/test_integration_real_inference.py -v

This test does NOT run as part of the normal CI suite.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

_SAMPLE_CLIP = Path(__file__).resolve().parent.parent.parent / "data" / "samples" / "08fd33_0.mp4"
VIDEO_PATH = os.environ.get(
    "FOOTBALL_VIDEO_PATH",
    str(_SAMPLE_CLIP),
)



def _models_ready() -> bool:
    from app.core.config import settings
    return (
        (settings.MODELS_DIR / "football-player-detection.pt").exists()
        and (settings.MODELS_DIR / "football-ball-detection.pt").exists()
    )


def _cuda_available() -> bool:
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        return False


skip_reason = "Integration test requires model weights + GPU + football video"
requires_integration = pytest.mark.skipif(
    not (Path(VIDEO_PATH).exists() and _models_ready() and _cuda_available()),
    reason=skip_reason,
)


@requires_integration
def test_real_inference_on_short_clip(tmp_path):
    """Process first 3 seconds of the real football video and check outputs."""
    from app.core.config import settings
    from app.schemas.tracking import JobRecord
    from app.services.tracking_pipeline import run_pipeline

    # Temporarily reduce FRAME_STRIDE and cap processing to 3 seconds
    video_path = Path(VIDEO_PATH)

    output_video = tmp_path / "annotated.mp4"
    observations = tmp_path / "observations.json"
    job = JobRecord()

    # Override stride for speed during test
    old_stride = settings.FRAME_STRIDE
    settings.FRAME_STRIDE = 3  # process every 3rd frame

    try:
        summary = run_pipeline(
            video_path=video_path,
            output_video_path=output_video,
            observations_path=observations,
            job=job,
            max_frames=60,
        )

    finally:
        settings.FRAME_STRIDE = old_stride

    # ── Structural checks ─────────────────────────────────────────────────────
    assert output_video.exists(), "Annotated video was not created"
    assert output_video.stat().st_size > 0, "Annotated video is empty"
    assert observations.exists(), "Observations JSON was not created"

    data = json.loads(observations.read_text())
    assert isinstance(data, list)

    # ── Observation checks ────────────────────────────────────────────────────
    if len(data) > 0:
        for obs in data[:5]:  # spot-check first 5
            assert "frame_index" in obs
            assert "timestamp_seconds" in obs
            assert "object_class" in obs
            assert "team" in obs
            assert "bbox" in obs
            assert "confidence" in obs

    # ── Summary checks ────────────────────────────────────────────────────────
    assert summary.frames_processed > 0
    print(f"\nReal inference summary: {summary}")
    print(f"Ball detected in {summary.ball_detected_frames} frames")
    print(f"Processing FPS: {summary.processing_fps}")
