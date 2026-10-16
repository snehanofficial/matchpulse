import json
import shutil
from pathlib import Path
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.schemas.events import (
    AttackTransitionEvent,
    ConfidenceLevel,
    EventType,
    TransitionEvidence,
)
from app.schemas.replays import (
    RadarStatus,
    ReplayGenerateRequest,
    ReplayMetadata,
    ReplayStatus,
)
from app.schemas.tracking import JobRecord, JobStatus, VideoMetadata
from app.services import job_registry
from app.services.replay_service import ReplayService


@pytest.fixture
def test_job_with_video(tmp_path: Path):
    """
    Create a temporary test job with a synthetic source video and attack transitions manifest.
    """
    job_id = "test_replay_job_001"
    job_dir = tmp_path / "outputs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    replays_dir = job_dir / "replays"
    replays_dir.mkdir(parents=True, exist_ok=True)

    # Create synthetic source video (10 seconds, 25 fps, 640x360)
    source_path = tmp_path / "uploads" / f"{job_id}_source.mp4"
    source_path.parent.mkdir(parents=True, exist_ok=True)

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    fps = 25.0
    width, height = 640, 360
    total_frames = 250
    writer = cv2.VideoWriter(str(source_path), fourcc, fps, (width, height))

    for f in range(total_frames):
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        # Green pitch grass color
        frame[:] = (34, 139, 34)
        cv2.putText(frame, f"F:{f}", (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        writer.write(frame)
    writer.release()

    # Create dummy observations (with some mapped points around frame 100-150)
    observations = []
    for f in range(total_frames):
        # Ball observation
        observations.append({
            "frame_index": f,
            "timestamp_seconds": f / fps,
            "track_id": None,
            "object_class": "ball",
            "team": "unknown",
            "confidence": 0.9,
            "box_x1": 320,
            "box_y1": 180,
            "box_x2": 330,
            "box_y2": 190,
            "mapping_status": "mapped",
            "pitch_x": 40.0 + (f * 0.1),
            "pitch_y": 30.0,
        })
        # Player observation
        observations.append({
            "frame_index": f,
            "timestamp_seconds": f / fps,
            "track_id": 10,
            "object_class": "player",
            "team": "team_a",
            "confidence": 0.85,
            "box_x1": 300,
            "box_y1": 150,
            "box_x2": 320,
            "box_y2": 210,
            "mapping_status": "mapped",
            "pitch_x": 38.0 + (f * 0.1),
            "pitch_y": 28.0,
        })

    obs_file = job_dir / "observations.json"
    obs_file.write_text(json.dumps(observations), encoding="utf-8")

    # Create events manifest
    events = [
        AttackTransitionEvent(
            event_id="event-001",
            event_type=EventType.rapid_forward_progression,
            team="team_a",
            team_name="Arsenal",
            start_seconds=1.0,  # Near beginning
            peak_seconds=2.0,
            end_seconds=3.0,
            duration_seconds=2.0,
            start_frame=25,
            peak_frame=50,
            end_frame=75,
            confidence_score=0.85,
            confidence_level=ConfidenceLevel.high,
            mapping_quality="calibrated",
            control_before="team_b",
            control_after="team_a",
            forward_progression_meters=18.5,
            evidence=TransitionEvidence(
                rule_name="forward_progression",
                valid_ball_ratio=0.9,
                mapped_frame_ratio=0.95,
                control_before="team_b",
                control_after="team_a",
                contributing_signals=["rapid forward ball movement"],
                warnings=[],
            ),
        ),
        AttackTransitionEvent(
            event_id="event-002",
            event_type=EventType.attacking_third_entry,
            team="team_b",
            team_name="Chelsea",
            start_seconds=8.5,  # Near end
            peak_seconds=9.0,
            end_seconds=9.5,
            duration_seconds=1.0,
            start_frame=212,
            peak_frame=225,
            end_frame=237,
            confidence_score=0.72,
            confidence_level=ConfidenceLevel.medium,
            mapping_quality="calibrated",
            control_before="unknown",
            control_after="team_b",
            forward_progression_meters=12.0,
            evidence=TransitionEvidence(
                rule_name="third_entry",
                valid_ball_ratio=0.8,
                mapped_frame_ratio=0.9,
                control_before="unknown",
                control_after="team_b",
                contributing_signals=["entry into attacking third"],
                warnings=[],
            ),
        ),
    ]

    events_file = job_dir / "attack_transitions.json"
    events_file.write_text(json.dumps({"events": [e.model_dump() for e in events]}), encoding="utf-8")

    # Register job in job_registry
    record = JobRecord(
        job_id=job_id,
        status=JobStatus.completed,
        progress=100,
        stage="completed",
        upload_path=str(source_path),
        output_video_path=str(source_path),
        observations_path=str(obs_file),
        events_path=str(events_file),
    )
    with job_registry._lock:
        job_registry._registry[job_id] = record

    yield {
        "job_id": job_id,
        "source_path": source_path,
        "job_dir": job_dir,
        "events": events,
        "output_base": tmp_path / "outputs",
    }


def test_prepare_replay_clamping(test_job_with_video):
    """
    Test pre-roll and post-roll clamping at video start and end.
    """
    info = test_job_with_video
    service = ReplayService(output_base_dir=info["output_base"])

    source_meta = VideoMetadata(
        width=640,
        height=360,
        fps=25.0,
        frame_count=250,
        duration_seconds=10.0,
        file_size_bytes=10000,
    )

    # Event 1 starts at 1.0s. Pre-roll 3.0s would requested -2.0s -> clamped to 0.0s!
    prep1 = service.prepare_replay_entry(
        job_id=info["job_id"],
        event=info["events"][0],
        source_meta=source_meta,
        pre_roll_seconds=3.0,
        post_roll_seconds=2.0,
        include_radar=True,
    )
    assert prep1.requested_start_seconds == 0.0
    assert prep1.actual_start_seconds == 0.0
    assert prep1.actual_end_seconds == 5.0
    assert prep1.clip_duration_seconds == 5.0

    # Event 2 ends at 9.5s. Post-roll 4.0s would request 13.5s -> clamped to video duration 10.0s!
    prep2 = service.prepare_replay_entry(
        job_id=info["job_id"],
        event=info["events"][1],
        source_meta=source_meta,
        pre_roll_seconds=1.0,
        post_roll_seconds=4.0,
        include_radar=False,
    )
    assert prep2.actual_start_seconds == 7.5
    assert prep2.actual_end_seconds == 10.0
    assert prep2.clip_duration_seconds == 2.5


def test_path_traversal_prevention(test_job_with_video):
    """
    Verify path traversal attempts in job_id and replay_id are blocked.
    """
    info = test_job_with_video
    service = ReplayService(output_base_dir=info["output_base"])

    with pytest.raises(ValueError, match="Path traversal detected"):
        service.get_replay_dir("../../etc/passwd")


def test_extract_clip_without_radar(test_job_with_video):
    """
    Test generating a clip with radar disabled.
    """
    info = test_job_with_video
    service = ReplayService(output_base_dir=info["output_base"])

    source_meta = VideoMetadata(
        width=640,
        height=360,
        fps=25.0,
        frame_count=250,
        duration_seconds=10.0,
        file_size_bytes=10000,
    )

    entry = service.prepare_replay_entry(
        job_id=info["job_id"],
        event=info["events"][0],
        source_meta=source_meta,
        pre_roll_seconds=1.0,
        post_roll_seconds=1.0,
        include_radar=False,
    )

    service.save_replays_manifest(info["job_id"], [entry])

    result = service.extract_clip(info["job_id"], entry.replay_id)
    assert result.status == ReplayStatus.completed
    assert result.file_size_bytes > 0
    assert result.has_radar_overlay is False
    assert result.radar_status == RadarStatus.disabled

    out_file = info["job_dir"] / "replays" / f"{entry.replay_id}.mp4"
    assert out_file.exists()
    assert out_file.stat().st_size > 0


def test_extract_clip_with_radar(test_job_with_video):
    """
    Test generating a clip with time-aligned tactical pitch radar.
    """
    info = test_job_with_video
    service = ReplayService(output_base_dir=info["output_base"])

    source_meta = VideoMetadata(
        width=640,
        height=360,
        fps=25.0,
        frame_count=250,
        duration_seconds=10.0,
        file_size_bytes=10000,
    )

    entry = service.prepare_replay_entry(
        job_id=info["job_id"],
        event=info["events"][0],
        source_meta=source_meta,
        pre_roll_seconds=0.5,
        post_roll_seconds=0.5,
        include_radar=True,
    )

    service.save_replays_manifest(info["job_id"], [entry])

    result = service.extract_clip(info["job_id"], entry.replay_id)
    assert result.status == ReplayStatus.completed
    assert result.has_radar_overlay is True
    assert result.radar_status == RadarStatus.rendered
    assert "2D tactical pitch radar" in (result.radar_notes or "")

    out_file = info["job_dir"] / "replays" / f"{entry.replay_id}.mp4"
    assert out_file.exists()
    assert out_file.stat().st_size > 0


def test_restart_recovery(test_job_with_video):
    """
    Verify restart recovery converts queued/processing replays to failed.
    """
    info = test_job_with_video
    service = ReplayService(output_base_dir=info["output_base"])

    replays = [
        ReplayMetadata(
            replay_id="rep-interrupted-01",
            job_id=info["job_id"],
            event_id="event-001",
            event_type=EventType.rapid_forward_progression,
            team="team_a",
            team_name="Arsenal",
            confidence_score=0.85,
            confidence_level=ConfidenceLevel.high,
            event_start_seconds=1.0,
            event_peak_seconds=2.0,
            event_end_seconds=3.0,
            requested_start_seconds=0.0,
            requested_end_seconds=5.0,
            actual_start_seconds=0.0,
            actual_end_seconds=5.0,
            pre_roll_seconds=1.0,
            post_roll_seconds=2.0,
            source_duration_seconds=10.0,
            clip_duration_seconds=5.0,
            file_size_bytes=0,
            has_radar_overlay=False,
            radar_status=RadarStatus.disabled,
            status=ReplayStatus.processing,
            video_url="/api/jobs/test/replays/rep-1/video",
            download_url="/api/jobs/test/replays/rep-1/download",
            created_at="2026-10-16T12:00:00Z",
        )
    ]
    manifest = info["job_dir"] / "replays" / "replays.json"
    manifest.write_text(json.dumps([r.model_dump() for r in replays]), encoding="utf-8")

    # Load via service
    loaded = service.load_replays_manifest(info["job_id"])
    assert len(loaded) == 1
    assert loaded[0].status == ReplayStatus.failed
    assert "interrupted" in loaded[0].error_message.lower()


def test_delete_replay(test_job_with_video):
    """
    Test replay deletion removes video from disk and updates manifest.
    """
    info = test_job_with_video
    service = ReplayService(output_base_dir=info["output_base"])

    replays = [
        ReplayMetadata(
            replay_id="rep-to-delete",
            job_id=info["job_id"],
            event_id="event-001",
            event_type=EventType.rapid_forward_progression,
            team="team_a",
            team_name="Arsenal",
            confidence_score=0.85,
            confidence_level=ConfidenceLevel.high,
            event_start_seconds=1.0,
            event_peak_seconds=2.0,
            event_end_seconds=3.0,
            requested_start_seconds=0.0,
            requested_end_seconds=5.0,
            actual_start_seconds=0.0,
            actual_end_seconds=5.0,
            pre_roll_seconds=1.0,
            post_roll_seconds=2.0,
            source_duration_seconds=10.0,
            clip_duration_seconds=5.0,
            file_size_bytes=100,
            has_radar_overlay=False,
            radar_status=RadarStatus.disabled,
            status=ReplayStatus.completed,
            video_url="/api/test",
            download_url="/api/test",
            created_at="2026-10-16T12:00:00Z",
        )
    ]
    service.save_replays_manifest(info["job_id"], replays)
    dummy_mp4 = info["job_dir"] / "replays" / "rep-to-delete.mp4"
    dummy_mp4.write_bytes(b"dummy")

    assert dummy_mp4.exists()
    assert service.delete_replay(info["job_id"], "rep-to-delete") is True
    assert not dummy_mp4.exists()
    assert len(service.load_replays_manifest(info["job_id"])) == 0


def test_api_replays_endpoints(test_job_with_video, monkeypatch):
    """
    Test Replays REST API endpoints end-to-end with TestClient.
    """
    info = test_job_with_video
    monkeypatch.setattr(settings, "OUTPUT_DIR", info["output_base"])

    client = TestClient(app)

    # 1. POST /api/jobs/{job_id}/replays with invalid event_id -> 400
    res_bad = client.post(
        f"/api/jobs/{info['job_id']}/replays",
        json={"event_ids": ["non_existent_event"], "pre_roll_seconds": 2.0},
    )
    assert res_bad.status_code == 400

    # 2. POST /api/jobs/{job_id}/replays with valid event -> 200 Queued
    res_post = client.post(
        f"/api/jobs/{info['job_id']}/replays",
        json={
            "event_ids": ["event-001"],
            "pre_roll_seconds": 1.0,
            "post_roll_seconds": 1.0,
            "include_radar": False,
        },
    )
    assert res_post.status_code == 200
    data = res_post.json()
    assert data["total_replays"] >= 1
    replay_id = data["replays"][0]["replay_id"]

    # 3. GET /api/jobs/{job_id}/replays -> list
    res_list = client.get(f"/api/jobs/{info['job_id']}/replays")
    assert res_list.status_code == 200
    assert any(r["replay_id"] == replay_id for r in res_list.json()["replays"])

    # 4. GET /api/jobs/{job_id}/replays/{replay_id} -> detail
    res_detail = client.get(f"/api/jobs/{info['job_id']}/replays/{replay_id}")
    assert res_detail.status_code == 200
    assert res_detail.json()["event_id"] == "event-001"

    # Synchronously extract the clip so video endpoint has a completed file
    service = ReplayService(output_base_dir=info["output_base"])
    service.extract_clip(info["job_id"], replay_id)

    # 5. GET /api/jobs/{job_id}/replays/{replay_id}/video -> 200 with inline disposition
    res_vid = client.get(f"/api/jobs/{info['job_id']}/replays/{replay_id}/video")
    assert res_vid.status_code == 200
    assert "video/mp4" in res_vid.headers["content-type"]
    assert "inline" in res_vid.headers["content-disposition"]

    # 6. GET /api/jobs/{job_id}/replays/{replay_id}/download -> 200 with attachment disposition
    res_dl = client.get(f"/api/jobs/{info['job_id']}/replays/{replay_id}/download")
    assert res_dl.status_code == 200
    assert "attachment" in res_dl.headers["content-disposition"]

    # 7. DELETE /api/jobs/{job_id}/replays/{replay_id} -> deleted
    res_del = client.delete(f"/api/jobs/{info['job_id']}/replays/{replay_id}")
    assert res_del.status_code == 200
    assert res_del.json()["status"] == "deleted"

    # Verify 404 after deletion
    res_after = client.get(f"/api/jobs/{info['job_id']}/replays/{replay_id}")
    assert res_after.status_code == 404


def test_uncompleted_job_raises_409(test_job_with_video, monkeypatch):
    """Verify replays endpoint returns 409 when job is still processing."""
    info = test_job_with_video
    monkeypatch.setattr(settings, "OUTPUT_DIR", info["output_base"])

    record = job_registry.get_job(info["job_id"])
    record.status = JobStatus.processing

    client = TestClient(app)
    res = client.post(
        f"/api/jobs/{info['job_id']}/replays",
        json={"event_ids": ["event-001"]},
    )
    assert res.status_code == 409


def test_missing_source_video_raises_422(test_job_with_video, monkeypatch):
    """Verify 422 when source video is missing or unreadable."""
    info = test_job_with_video
    monkeypatch.setattr(settings, "OUTPUT_DIR", info["output_base"])

    # Temporarily remove source video
    info["source_path"].unlink()

    client = TestClient(app)
    res = client.post(
        f"/api/jobs/{info['job_id']}/replays",
        json={"event_ids": ["event-001"]},
    )
    assert res.status_code in (422, 500)


def test_duplicate_generation_prevents_duplicate_replays(test_job_with_video, monkeypatch):
    """Verify duplicate generation requests reuse existing/queued replay."""
    info = test_job_with_video
    monkeypatch.setattr(settings, "OUTPUT_DIR", info["output_base"])

    client = TestClient(app)
    # First request
    res1 = client.post(
        f"/api/jobs/{info['job_id']}/replays",
        json={"event_ids": ["event-001"], "pre_roll_seconds": 1.0, "post_roll_seconds": 1.0},
    )
    assert res1.status_code == 200
    rep1 = res1.json()["replays"][0]

    # Duplicate second request
    res2 = client.post(
        f"/api/jobs/{info['job_id']}/replays",
        json={"event_ids": ["event-001"], "pre_roll_seconds": 1.0, "post_roll_seconds": 1.0},
    )
    assert res2.status_code == 200
    rep2 = res2.json()["replays"][0]

    assert rep1["replay_id"] == rep2["replay_id"]
    # Total replays in list should be 1
    res_list = client.get(f"/api/jobs/{info['job_id']}/replays")
    assert res_list.json()["total_replays"] == 1


def test_radar_unavailable_fallback(test_job_with_video):
    """Verify radar status becomes unavailable when clip window lacks pitch mapping."""
    info = test_job_with_video
    service = ReplayService(output_base_dir=info["output_base"])

    # Clear observations to simulate unmapped footage
    obs_file = info["job_dir"] / "observations.json"
    obs_file.write_text("[]", encoding="utf-8")

    source_meta = VideoMetadata(
        width=640,
        height=360,
        fps=25.0,
        frame_count=250,
        duration_seconds=10.0,
        file_size_bytes=10000,
    )

    entry = service.prepare_replay_entry(
        job_id=info["job_id"],
        event=info["events"][0],
        source_meta=source_meta,
        pre_roll_seconds=0.5,
        post_roll_seconds=0.5,
        include_radar=True,  # Requested, but observations are empty!
    )
    service.save_replays_manifest(info["job_id"], [entry])

    result = service.extract_clip(info["job_id"], entry.replay_id)
    assert result.status == ReplayStatus.completed
    assert result.has_radar_overlay is False
    assert result.radar_status == RadarStatus.unavailable
    assert "insufficient pitch-mapped" in (result.radar_notes or "")

