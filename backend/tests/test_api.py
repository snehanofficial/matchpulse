"""
API integration tests: health, upload validation, job lifecycle.
Uses TestClient + mocked pipeline — no GPU, no model weights required.
"""
from __future__ import annotations

import io
import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.tracking import JobStatus


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _make_synthetic_mp4(n_frames: int = 10, fps: float = 25.0) -> bytes:
    """Return bytes of a minimal synthetic MP4."""
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
        path = Path(f.name)

    w, h = 160, 120
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, (w, h))
    for i in range(n_frames):
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        frame[:, :, i % 3] = 200
        writer.write(frame)
    writer.release()
    data = path.read_bytes()
    path.unlink()
    return data


# ── Health ────────────────────────────────────────────────────────────────────

def test_health_returns_ok(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "device" in body
    assert "model_ready" in body


# ── Job creation — invalid uploads ────────────────────────────────────────────

def test_upload_wrong_extension(client):
    r = client.post(
        "/api/jobs",
        files={"file": ("test.txt", b"hello", "text/plain")},
    )
    assert r.status_code == 415


def test_upload_corrupt_video(client):
    r = client.post(
        "/api/jobs",
        files={"file": ("test.mp4", b"\x00\xff" * 100, "video/mp4")},
    )
    assert r.status_code == 422


def test_upload_empty_file(client):
    r = client.post(
        "/api/jobs",
        files={"file": ("test.mp4", b"", "video/mp4")},
    )
    # Empty file is corrupt — OpenCV will reject it
    assert r.status_code in (422, 415)


# ── Job creation — valid upload (mocked pipeline) ─────────────────────────────

@pytest.fixture
def valid_video_bytes():
    return _make_synthetic_mp4(n_frames=10)


def test_upload_valid_video_returns_202(client, valid_video_bytes):
    """Upload a valid video; mock run_pipeline so no GPU is needed."""
    from app.schemas.tracking import TrackingSummary

    mock_summary = TrackingSummary(
        frames_processed=10,
        duration_seconds=0.4,
        total_observations=30,
        player_tracks=3,
        ball_detected_frames=5,
        team_a_player_count=1,
        team_b_player_count=1,
        unknown_team_count=1,
    )

    with patch("app.api.routes.jobs._run_job_background"):
        r = client.post(
            "/api/jobs",
            files={"file": ("match.mp4", valid_video_bytes, "video/mp4")},
        )

    assert r.status_code == 202
    body = r.json()
    assert "job_id" in body
    assert body["status"] == JobStatus.queued


# ── Job status ────────────────────────────────────────────────────────────────

def test_get_unknown_job_returns_404(client):
    r = client.get("/api/jobs/doesnotexist")
    assert r.status_code == 404


def test_get_job_status_after_create(client, valid_video_bytes):
    with patch("app.api.routes.jobs._run_job_background"):
        r = client.post(
            "/api/jobs",
            files={"file": ("match.mp4", valid_video_bytes, "video/mp4")},
        )
    job_id = r.json()["job_id"]

    r2 = client.get(f"/api/jobs/{job_id}")
    assert r2.status_code == 200
    body = r2.json()
    assert body["job_id"] == job_id
    assert body["status"] in [s.value for s in JobStatus]


# ── Results before completion ────────────────────────────────────────────────

def test_results_before_completion_returns_409(client, valid_video_bytes):
    with patch("app.api.routes.jobs._run_job_background"):
        r = client.post(
            "/api/jobs",
            files={"file": ("match.mp4", valid_video_bytes, "video/mp4")},
        )
    job_id = r.json()["job_id"]
    r2 = client.get(f"/api/jobs/{job_id}/results")
    assert r2.status_code == 409


# ── Path traversal protection ─────────────────────────────────────────────────

def test_video_endpoint_unknown_job(client):
    r = client.get("/api/jobs/fakejobid/video")
    assert r.status_code == 404
