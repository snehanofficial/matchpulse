"""
Tests for tracking schemas: serialisation, validation, defaults.
No GPU or model weights required.
"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas.tracking import (
    BoundingBox,
    JobRecord,
    JobStatus,
    ObjectClass,
    TeamLabel,
    TrackObservation,
    TrackingSummary,
    VideoMetadata,
)


def test_bounding_box_geometry():
    bb = BoundingBox(x1=10, y1=20, x2=50, y2=80)
    assert bb.width == 40
    assert bb.height == 60
    assert bb.cx == 30.0
    assert bb.cy == 50.0


def test_track_observation_defaults():
    obs = TrackObservation(
        frame_index=0,
        timestamp_seconds=0.0,
        object_class=ObjectClass.player,
        bbox=BoundingBox(x1=0, y1=0, x2=10, y2=20),
        confidence=0.85,
        footpoint_x=5.0,
        footpoint_y=20.0,
    )
    assert obs.team == TeamLabel.unknown
    assert obs.track_id is None


def test_track_observation_confidence_bounds():
    with pytest.raises(ValidationError):
        TrackObservation(
            frame_index=0,
            timestamp_seconds=0.0,
            object_class=ObjectClass.player,
            bbox=BoundingBox(x1=0, y1=0, x2=10, y2=20),
            confidence=1.5,  # out of range
            footpoint_x=5,
            footpoint_y=20,
        )


def test_job_record_defaults():
    job = JobRecord()
    assert job.status == JobStatus.queued
    assert job.progress == 0
    assert len(job.job_id) == 32  # uuid4 hex


def test_tracking_summary_serialisation():
    s = TrackingSummary(
        frames_processed=100,
        duration_seconds=4.0,
        total_observations=500,
        player_tracks=20,
        ball_detected_frames=60,
        team_a_player_count=10,
        team_b_player_count=9,
        unknown_team_count=1,
    )
    d = s.model_dump()
    assert d["frames_processed"] == 100
    assert d["processing_fps"] is None


def test_video_metadata_optional_fields():
    meta = VideoMetadata(width=1920, height=1080, fps=30.0, frame_count=None, duration_seconds=None)
    assert meta.frame_count is None
    assert meta.codec is None


def test_object_class_values():
    assert ObjectClass.ball == "ball"
    assert ObjectClass.player == "player"
    assert ObjectClass.referee == "referee"


def test_team_label_values():
    assert TeamLabel.team_a == "team_a"
    assert TeamLabel.unknown == "unknown"
