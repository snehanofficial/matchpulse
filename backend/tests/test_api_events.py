"""
API integration tests for Phase 4: Attack Transition Finder.
"""
from __future__ import annotations

import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.schemas.events import EventType
from app.schemas.spatial import AttackingDirection, MatchContextConfig
from app.schemas.tracking import JobRecord, JobStatus
from app.services import job_registry


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def completed_job_with_events(tmp_path):
    job_id = "test_events_job_001"
    out_dir = settings.OUTPUT_DIR / job_id
    out_dir.mkdir(parents=True, exist_ok=True)

    observations = []
    # 15 frames of Team A near ball (dt=0.04s)
    for i in range(15):
        ts = round(i * 0.04, 2)
        observations.append({
            "frame_index": i,
            "timestamp_seconds": ts,
            "track_id": 1,
            "object_class": "player",
            "team": "team_a",
            "bbox": {"x1": 500, "y1": 500, "x2": 530, "y2": 560},
            "pitch_x": 40.0,
            "pitch_y": 30.0,
            "mapping_status": "mapped",
            "confidence": 0.9,
        })
        observations.append({
            "frame_index": i,
            "timestamp_seconds": ts,
            "track_id": None,
            "object_class": "ball",
            "team": "unknown",
            "bbox": {"x1": 510, "y1": 555, "x2": 520, "y2": 565},
            "pitch_x": 40.2,
            "pitch_y": 30.0,
            "mapping_status": "mapped",
            "confidence": 0.85,
        })

    # 15 frames of Team B near ball (dt=0.04s) -> sustained control change!
    for i in range(15, 30):
        ts = round(i * 0.04, 2)
        observations.append({
            "frame_index": i,
            "timestamp_seconds": ts,
            "track_id": 2,
            "object_class": "player",
            "team": "team_b",
            "bbox": {"x1": 500, "y1": 500, "x2": 530, "y2": 560},
            "pitch_x": 55.0,
            "pitch_y": 30.0,
            "mapping_status": "mapped",
            "confidence": 0.9,
        })
        observations.append({
            "frame_index": i,
            "timestamp_seconds": ts,
            "track_id": None,
            "object_class": "ball",
            "team": "unknown",
            "bbox": {"x1": 510, "y1": 555, "x2": 520, "y2": 565},
            "pitch_x": 55.2,
            "pitch_y": 30.0,
            "mapping_status": "mapped",
            "confidence": 0.85,
        })

    obs_file = out_dir / "observations.json"
    obs_file.write_text(json.dumps(observations, indent=2), encoding="utf-8")

    context = MatchContextConfig(
        team_a_name="Arsenal",
        team_b_name="Chelsea",
        team_a_direction=AttackingDirection.left_to_right,
        team_b_direction=AttackingDirection.right_to_left,
    )
    (out_dir / "match_context.json").write_text(context.model_dump_json(indent=2), encoding="utf-8")

    record = JobRecord(
        job_id=job_id,
        status=JobStatus.completed,
        progress=100,
        stage="completed",
        observations_path=str(obs_file),
        match_context=context,
    )
    job_registry._registry[job_id] = record

    yield job_id

    # Cleanup
    job_registry._registry.pop(job_id, None)
    import shutil
    shutil.rmtree(out_dir, ignore_errors=True)


def test_get_events_summary_endpoint(client, completed_job_with_events):
    """GET /api/jobs/{id}/events/summary returns aggregated summary."""
    res = client.get(f"/api/jobs/{completed_job_with_events}/events/summary")
    assert res.status_code == 200
    data = res.json()
    assert data["job_id"] == completed_job_with_events
    assert data["total_events"] >= 1
    assert "events_by_type" in data
    assert "events_by_team" in data
    assert len(data["events"]) >= 1


def test_list_events_with_filtering(client, completed_job_with_events):
    """GET /api/jobs/{id}/events returns event list and filters by team/type."""
    res = client.get(f"/api/jobs/{completed_job_with_events}/events")
    assert res.status_code == 200
    events = res.json()
    assert isinstance(events, list)
    assert len(events) >= 1

    # Filter by team_b
    res_b = client.get(f"/api/jobs/{completed_job_with_events}/events?team=team_b")
    assert res_b.status_code == 200
    for e in res_b.json():
        assert e["team"] == "team_b"

    # Filter by nonexistent team
    res_unk = client.get(f"/api/jobs/{completed_job_with_events}/events?team=team_unknown_nonexistent")
    assert res_unk.status_code == 200
    assert len(res_unk.json()) == 0


def test_get_event_detail_valid_and_404(client, completed_job_with_events):
    """GET /api/jobs/{id}/events/{event_id} returns event detail or 404."""
    # List first event
    list_res = client.get(f"/api/jobs/{completed_job_with_events}/events")
    events = list_res.json()
    assert len(events) >= 1
    target_id = events[0]["event_id"]

    res = client.get(f"/api/jobs/{completed_job_with_events}/events/{target_id}")
    assert res.status_code == 200
    ev = res.json()
    assert ev["event_id"] == target_id
    assert "evidence" in ev
    assert "start_seconds" in ev

    # Nonexistent event
    res_404 = client.get(f"/api/jobs/{completed_job_with_events}/events/event-999")
    assert res_404.status_code == 404


def test_get_control_estimates_endpoint(client, completed_job_with_events):
    """GET /api/jobs/{id}/control returns diagnostic frame estimates."""
    res = client.get(f"/api/jobs/{completed_job_with_events}/control")
    assert res.status_code == 200
    ctrl = res.json()
    assert isinstance(ctrl, list)
    assert len(ctrl) >= 20
    assert ctrl[0]["frame_index"] == 0
    assert "likely_team" in ctrl[0]


def test_get_results_includes_events(client, completed_job_with_events):
    """GET /api/jobs/{id}/results includes events_url and events_summary."""
    res = client.get(f"/api/jobs/{completed_job_with_events}/results")
    assert res.status_code == 200
    data = res.json()
    assert data["events_url"] == f"/api/jobs/{completed_job_with_events}/events"
    assert data["events_summary"] is not None
    assert data["events_summary"]["total_events"] >= 1


def test_events_endpoint_incomplete_job_returns_409(client):
    """Calling events endpoint before job is completed returns 409."""
    job = job_registry.create_job()
    res = client.get(f"/api/jobs/{job.job_id}/events")
    assert res.status_code == 409


def test_events_endpoint_unknown_job_returns_404(client):
    """Calling events endpoint for nonexistent job returns 404."""
    res = client.get("/api/jobs/nonexistent-job-xyz/events")
    assert res.status_code == 404
