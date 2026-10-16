"""
Pydantic schemas for tracking observations and job management.
These are the machine-readable output contracts for Phase 1.
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


# ── Object classes ────────────────────────────────────────────────────────────

class ObjectClass(str, Enum):
    ball = "ball"
    player = "player"
    goalkeeper = "goalkeeper"
    referee = "referee"
    unknown = "unknown"


class TeamLabel(str, Enum):
    team_a = "team_a"
    team_b = "team_b"
    unknown = "unknown"


# ── Per-frame detection ───────────────────────────────────────────────────────

class BoundingBox(BaseModel):
    """Pixel-space bounding box (origin = top-left corner)."""
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def width(self) -> float:
        return self.x2 - self.x1

    @property
    def height(self) -> float:
        return self.y2 - self.y1

    @property
    def cx(self) -> float:
        return (self.x1 + self.x2) / 2

    @property
    def cy(self) -> float:
        return (self.y1 + self.y2) / 2


class TrackObservation(BaseModel):
    """
    A single tracked object observation at a specific frame.
    Missing ball detections are represented by the absence of a record,
    never by fabricated coordinates.
    """
    frame_index: int = Field(description="0-based frame number")
    timestamp_seconds: float = Field(description="Wall-clock time from video start")
    track_id: Optional[int] = Field(
        default=None,
        description="Tracker-assigned persistent ID; None for ball (not tracked by ID)",
    )
    object_class: ObjectClass
    team: TeamLabel = TeamLabel.unknown
    bbox: BoundingBox
    confidence: float = Field(ge=0.0, le=1.0)
    # Pixel footpoint (bottom-centre of bbox) for proximity calculations
    footpoint_x: float
    footpoint_y: float


# ── Video metadata ────────────────────────────────────────────────────────────

class VideoMetadata(BaseModel):
    width: int
    height: int
    fps: float
    frame_count: Optional[int]
    duration_seconds: Optional[float]
    codec: Optional[str] = None


# ── Job management ────────────────────────────────────────────────────────────

class JobStatus(str, Enum):
    queued = "queued"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class JobRecord(BaseModel):
    job_id: str = Field(default_factory=lambda: uuid4().hex)
    status: JobStatus = JobStatus.queued
    progress: int = Field(default=0, ge=0, le=100)
    stage: str = "queued"
    error: Optional[str] = None
    # Paths stored server-side only; never exposed directly in API responses
    upload_path: Optional[str] = None
    output_video_path: Optional[str] = None
    observations_path: Optional[str] = None


# ── API response shapes ───────────────────────────────────────────────────────

class JobCreateResponse(BaseModel):
    job_id: str
    status: JobStatus


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    progress: int
    stage: str
    error: Optional[str] = None


class TrackingSummary(BaseModel):
    frames_processed: int
    duration_seconds: Optional[float]
    total_observations: int
    player_tracks: int
    ball_detected_frames: int
    team_a_player_count: int
    team_b_player_count: int
    unknown_team_count: int
    processing_fps: Optional[float] = None


class JobResultResponse(BaseModel):
    job_id: str
    video_url: Optional[str] = None
    observations_url: Optional[str] = None
    summary: Optional[TrackingSummary] = None
    metadata: Optional[VideoMetadata] = None


class HealthResponse(BaseModel):
    status: str
    device: str
    model_ready: bool
    version: str
