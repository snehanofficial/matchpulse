"""
Tests for video I/O: validation, metadata extraction, frame iteration.
These tests do NOT require GPU or model weights.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import cv2
import numpy as np
import pytest

from app.services.video_io import (
    VideoValidationError,
    create_video_writer,
    iter_frames,
    validate_and_get_metadata,
)


# ── Fixtures ──────────────────────────────────────────────────────────────────

def _make_test_video(path: Path, n_frames: int = 10, fps: float = 25.0) -> None:
    """Write a minimal synthetic MP4 with coloured frames."""
    w, h = 320, 240
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, (w, h))
    assert writer.isOpened(), "Test VideoWriter failed to open"
    for i in range(n_frames):
        colour = (i * 20 % 255, 100, 200)
        frame = np.full((h, w, 3), colour, dtype=np.uint8)
        writer.write(frame)
    writer.release()


@pytest.fixture
def synthetic_video(tmp_path):
    p = tmp_path / "test.mp4"
    _make_test_video(p, n_frames=25, fps=25.0)
    return p


# ── validate_and_get_metadata ─────────────────────────────────────────────────

def test_metadata_valid_video(synthetic_video):
    meta = validate_and_get_metadata(synthetic_video)
    assert meta.width == 320
    assert meta.height == 240
    assert meta.fps == pytest.approx(25.0, abs=1.0)
    assert meta.frame_count == 25 or meta.frame_count is None  # some codecs lie


def test_metadata_nonexistent_file(tmp_path):
    with pytest.raises(VideoValidationError, match="not found"):
        validate_and_get_metadata(tmp_path / "ghost.mp4")


def test_metadata_empty_file(tmp_path):
    empty = tmp_path / "empty.mp4"
    empty.write_bytes(b"")
    with pytest.raises(VideoValidationError):
        validate_and_get_metadata(empty)


def test_metadata_corrupt_file(tmp_path):
    corrupt = tmp_path / "corrupt.mp4"
    corrupt.write_bytes(b"\x00\xFF\xAB\xCD" * 100)
    with pytest.raises(VideoValidationError):
        validate_and_get_metadata(corrupt)


# ── iter_frames ───────────────────────────────────────────────────────────────

def test_iter_frames_count(synthetic_video):
    frames = list(iter_frames(synthetic_video))
    assert len(frames) == 25


def test_iter_frames_stride(synthetic_video):
    frames = list(iter_frames(synthetic_video, stride=5))
    assert len(frames) == 5


def test_iter_frames_max_frames(synthetic_video):
    frames = list(iter_frames(synthetic_video, max_frames=3))
    assert len(frames) == 3


def test_iter_frames_timestamps(synthetic_video):
    frames = list(iter_frames(synthetic_video))
    ts = [f[1] for f in frames]
    assert ts[0] == pytest.approx(0.0, abs=0.1)
    assert ts[-1] > 0.0


def test_iter_frames_resize(synthetic_video):
    frames = list(iter_frames(synthetic_video, resize_width=160))
    _, _, frame = frames[0]
    assert frame.shape[1] == 160


def test_iter_frames_nonexistent(tmp_path):
    with pytest.raises(VideoValidationError):
        list(iter_frames(tmp_path / "ghost.mp4"))


# ── create_video_writer ───────────────────────────────────────────────────────

def test_create_video_writer(tmp_path):
    out = tmp_path / "out.mp4"
    writer = create_video_writer(out, fps=25.0, width=320, height=240)
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    for _ in range(5):
        writer.write(frame)
    writer.release()
    assert out.exists()
    assert out.stat().st_size > 0
