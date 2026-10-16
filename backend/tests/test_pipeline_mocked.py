"""
Tests for the tracking pipeline with fully mocked model inference.
No GPU, no model weights, no internet required.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
import pytest

from app.schemas.tracking import JobRecord, JobStatus


def _make_video(path: Path, n_frames: int = 10, fps: float = 25.0) -> None:
    w, h = 160, 120
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, (w, h))
    assert writer.isOpened()
    for i in range(n_frames):
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        frame[:, :, i % 3] = 150
        writer.write(frame)
    writer.release()


@pytest.fixture
def synthetic_video(tmp_path):
    p = tmp_path / "match.mp4"
    _make_video(p, n_frames=15)
    return p


def _make_empty_detections():
    """Return an sv.Detections-like mock with zero detections."""
    det = MagicMock()
    det.__len__ = MagicMock(return_value=0)
    det.xyxy = np.zeros((0, 4))
    det.class_id = np.zeros((0,), dtype=int)
    det.confidence = np.zeros((0,))
    det.tracker_id = None
    det.__getitem__ = MagicMock(return_value=det)
    return det


def _patch_detector():
    """Context manager that patches FootballDetector to return empty detections."""
    mock_det = MagicMock()
    empty = _make_empty_detections()
    mock_det.detect.return_value = MagicMock(
        players=empty,
        ball=empty,
        ball_detected=False,
    )
    mock_det.detect.return_value.player_mask = MagicMock(return_value=empty)
    return mock_det


def test_pipeline_runs_end_to_end_with_mocks(synthetic_video, tmp_path):
    """Full pipeline run with mocked detector + tracker → should not raise."""
    from app.services.tracking_pipeline import run_pipeline

    output_video = tmp_path / "out.mp4"
    observations = tmp_path / "obs.json"
    job = JobRecord()

    empty = _make_empty_detections()
    mock_detector_instance = MagicMock()
    mock_detector_instance.detect.return_value.players = empty
    mock_detector_instance.detect.return_value.ball = empty
    mock_detector_instance.detect.return_value.ball_detected = False
    mock_detector_instance.detect.return_value.player_mask = MagicMock(return_value=empty)

    mock_tracker_instance = MagicMock()
    mock_tracker_instance.update.return_value = empty
    mock_tracker_instance.reset.return_value = None

    with (
        patch("app.services.tracking_pipeline.FootballDetector",
              return_value=mock_detector_instance),
        patch("app.services.tracking_pipeline.PlayerTracker",
              return_value=mock_tracker_instance),
    ):
        summary = run_pipeline(
            video_path=synthetic_video,
            output_video_path=output_video,
            observations_path=observations,
            job=job,
        )

    assert summary.frames_processed == 15
    assert summary.ball_detected_frames == 0
    assert output_video.exists()
    assert observations.exists()

    # Observations file should be valid JSON
    data = json.loads(observations.read_text())
    assert isinstance(data, list)


def test_pipeline_progress_callback(synthetic_video, tmp_path):
    """Progress callback should be called and reach 100."""
    from app.services.tracking_pipeline import run_pipeline

    progress_log = []

    def cb(pct, stage):
        progress_log.append((pct, stage))

    empty = _make_empty_detections()
    mock_det_instance = MagicMock()
    mock_det_instance.detect.return_value.players = empty
    mock_det_instance.detect.return_value.ball = empty
    mock_det_instance.detect.return_value.ball_detected = False
    mock_det_instance.detect.return_value.player_mask = MagicMock(return_value=empty)

    mock_tracker_instance = MagicMock()
    mock_tracker_instance.update.return_value = empty

    with (
        patch("app.services.tracking_pipeline.FootballDetector",
              return_value=mock_det_instance),
        patch("app.services.tracking_pipeline.PlayerTracker",
              return_value=mock_tracker_instance),
    ):
        run_pipeline(
            video_path=synthetic_video,
            output_video_path=tmp_path / "out.mp4",
            observations_path=tmp_path / "obs.json",
            job=JobRecord(),
            progress_cb=cb,
        )

    assert len(progress_log) > 0
    last_pct, last_stage = progress_log[-1]
    assert last_pct == 100
    assert last_stage == "completed"


def test_pipeline_empty_detections_no_ball_observation(synthetic_video, tmp_path):
    """With zero detections, ball_detected_frames must be 0 — no fabrication."""
    from app.services.tracking_pipeline import run_pipeline

    empty = _make_empty_detections()
    mock_det_instance = MagicMock()
    mock_det_instance.detect.return_value.players = empty
    mock_det_instance.detect.return_value.ball = empty
    mock_det_instance.detect.return_value.ball_detected = False
    mock_det_instance.detect.return_value.player_mask = MagicMock(return_value=empty)

    mock_tracker_instance = MagicMock()
    mock_tracker_instance.update.return_value = empty

    with (
        patch("app.services.tracking_pipeline.FootballDetector",
              return_value=mock_det_instance),
        patch("app.services.tracking_pipeline.PlayerTracker",
              return_value=mock_tracker_instance),
    ):
        summary = run_pipeline(
            video_path=synthetic_video,
            output_video_path=tmp_path / "out.mp4",
            observations_path=tmp_path / "obs.json",
            job=JobRecord(),
        )

    assert summary.ball_detected_frames == 0
    # Observations should only contain non-ball entries (which is empty here)
    data = json.loads((tmp_path / "obs.json").read_text())
    ball_obs = [o for o in data if o["object_class"] == "ball"]
    assert len(ball_obs) == 0
