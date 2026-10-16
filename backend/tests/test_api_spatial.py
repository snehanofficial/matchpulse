"""
Tests for Match Context and Spatial Analytics API integration (Phase 3).
"""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.schemas.spatial import AttackingDirection, MatchContextConfig
from app.schemas.tracking import JobRecord, JobStatus
from app.services import job_registry


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def completed_job_with_observations(tmp_path):
    """Create a mock completed job with real observations on disk."""
    job_id = "test_spatial_job_001"
    out_dir = settings.OUTPUT_DIR / job_id
    out_dir.mkdir(parents=True, exist_ok=True)

    observations = [
        {
            "frame_index": 0,
            "timestamp_seconds": 0.0,
            "track_id": 1,
            "object_class": "player",
            "team": "team_a",
            "bbox": {"x1": 100, "y1": 100, "x2": 150, "y2": 200},
            "confidence": 0.95,
            "footpoint_x": 125,
            "footpoint_y": 200,
            "pitch_x": 20.0,
            "pitch_y": 34.0,
            "mapping_status": "mapped",
        },
        {
            "frame_index": 25,
            "timestamp_seconds": 1.0,
            "track_id": 1,
            "object_class": "player",
            "team": "team_a",
            "bbox": {"x1": 110, "y1": 100, "x2": 160, "y2": 200},
            "confidence": 0.94,
            "footpoint_x": 135,
            "footpoint_y": 200,
            "pitch_x": 26.0,
            "pitch_y": 34.0,
            "mapping_status": "mapped",
        },
        {
            "frame_index": 0,
            "timestamp_seconds": 0.0,
            "track_id": 2,
            "object_class": "player",
            "team": "team_b",
            "bbox": {"x1": 500, "y1": 100, "x2": 550, "y2": 200},
            "confidence": 0.91,
            "footpoint_x": 525,
            "footpoint_y": 200,
            "pitch_x": 80.0,
            "pitch_y": 34.0,
            "mapping_status": "mapped",
        },
        {
            "frame_index": 25,
            "timestamp_seconds": 1.0,
            "track_id": 2,
            "object_class": "player",
            "team": "team_b",
            "bbox": {"x1": 490, "y1": 100, "x2": 540, "y2": 200},
            "confidence": 0.92,
            "footpoint_x": 515,
            "footpoint_y": 200,
            "pitch_x": 72.0,
            "pitch_y": 34.0,
            "mapping_status": "mapped",
        },
    ]

    obs_file = out_dir / "observations.json"
    obs_file.write_text(json.dumps(observations), encoding="utf-8")

    record = JobRecord(
        job_id=job_id,
        status=JobStatus.completed,
        progress=100,
        stage="completed",
        observations_path=str(obs_file),
    )
    job_registry._registry[job_id] = record
    yield job_id


def test_create_job_with_valid_match_context(client, monkeypatch):
    """Submitting valid match_context when creating a job is accepted."""
    monkeypatch.setattr(
        "app.api.routes.jobs.validate_and_get_metadata",
        lambda p: None,
    )

    ctx = {
        "team_a_name": "Liverpool",
        "team_b_name": "Man City",
        "team_a_direction": "left_to_right",
        "team_b_direction": "right_to_left",
    }

    dummy_content = b"\x00\x00\x00 ftypisom" + b"x" * 1024
    files = {"file": ("match.mp4", dummy_content, "video/mp4")}
    data = {"match_context": json.dumps(ctx)}

    response = client.post("/api/jobs", files=files, data=data)
    assert response.status_code == 202
    data_out = response.json()
    assert "job_id" in data_out
    assert data_out["status"] == "queued"


def test_create_job_with_invalid_match_context(client, monkeypatch):
    """Submitting invalid match_context fails loudly with 422 validation error."""
    monkeypatch.setattr(
        "app.api.routes.jobs.validate_and_get_metadata",
        lambda p: None,
    )

    dummy_content = b"\x00\x00\x00 ftypisom" + b"x" * 1024
    files = {"file": ("match.mp4", dummy_content, "video/mp4")}
    # Invalid speed threshold (must be > 0 and <= 25)
    data = {"match_context": json.dumps({"max_plausible_speed_mps": -5.0})}

    response = client.post("/api/jobs", files=files, data=data)
    assert response.status_code == 422
    assert "match_context" in response.text


def test_get_and_put_match_context(client, completed_job_with_observations):
    """Verify reading and updating match context on a completed job."""
    job_id = completed_job_with_observations

    # GET default context
    get_res = client.get(f"/api/jobs/{job_id}/context")
    assert get_res.status_code == 200
    ctx_data = get_res.json()
    assert ctx_data["team_a_name"] == "Team A"

    # PUT updated context
    updated_ctx = {
        "team_a_name": "Barcelona",
        "team_b_name": "Real Madrid",
        "team_a_direction": "left_to_right",
        "team_b_direction": "right_to_left",
    }
    put_res = client.put(f"/api/jobs/{job_id}/context", json=updated_ctx)
    assert put_res.status_code == 200
    analytics = put_res.json()

    assert analytics["job_id"] == job_id
    assert analytics["team_summaries"]["team_a"]["team_name"] == "Barcelona"
    # Player 1 moved from x=20 to x=26 -> +6m forward progression
    assert analytics["team_summaries"]["team_a"]["total_forward_progression_meters"] == 6.0
    # Player 2 moved from x=80 to x=72 -> +8m forward progression towards x=0
    assert analytics["team_summaries"]["team_b"]["total_forward_progression_meters"] == 8.0


def test_get_spatial_analytics_endpoint(client, completed_job_with_observations):
    """Verify dedicated spatial analytics endpoint returns valid diagnostics."""
    job_id = completed_job_with_observations
    res = client.get(f"/api/jobs/{job_id}/spatial-analytics")
    assert res.status_code == 200
    data = res.json()

    assert data["job_id"] == job_id
    assert "mapping_quality" in data
    assert data["mapping_quality"]["mapped_observations"] == 4
    assert len(data["player_summaries"]) == 2


def test_get_results_includes_spatial_analytics(client, completed_job_with_observations):
    """GET /api/jobs/{job_id}/results includes spatial_analytics and match_context."""
    job_id = completed_job_with_observations
    res = client.get(f"/api/jobs/{job_id}/results")
    assert res.status_code == 200
    data = res.json()

    assert "match_context" in data
    assert "spatial_analytics" in data
    assert data["spatial_analytics"]["mapping_quality"]["total_observations"] == 4
