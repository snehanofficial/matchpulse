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


# ── Pitch mapping status ───────────────────────────────────────────────────────

class MappingStatus(str, Enum):
    mapped = "mapped"
    unmapped = "unmapped"
    out_of_bounds = "out_of_bounds"
    invalid_calibration = "invalid_calibration"


class CalibrationPoint(BaseModel):
    """A correspondence point between pixel space and real-world pitch meters."""
    pixel_x: float
    pixel_y: float
    pitch_x: float = Field(description="X coordinate on pitch in meters [0..105]")
    pitch_y: float = Field(description="Y coordinate on pitch in meters [0..68]")
    name: Optional[str] = None


class PitchCalibration(BaseModel):
    """Complete pitch calibration state and diagnostics."""
    points: list[CalibrationPoint] = Field(default_factory=list)
    reprojection_error_meters: Optional[float] = None
    homography_matrix: Optional[list[list[float]]] = None
    is_valid: bool = False
    error_message: Optional[str] = None
    pitch_length_meters: float = 105.0
    pitch_width_meters: float = 68.0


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
    # Pixel footpoint (bottom-centre of bbox for players, center for ball)
    footpoint_x: float
    footpoint_y: float

    # ── Phase 2: Tactical & Normalized Coordinates ───────────────────────────
    # Pixel anchor coordinates used for ground-plane projection
    anchor_x: Optional[float] = None
    anchor_y: Optional[float] = None
    # Real-world pitch coordinates in meters (origin = top-left corner, length=105m, width=68m)
    pitch_x: Optional[float] = Field(default=None, description="Pitch X coordinate in meters [0..105]")
    pitch_y: Optional[float] = Field(default=None, description="Pitch Y coordinate in meters [0..68]")
    # Normalized coordinates [0.0..1.0] across pitch length and width
    x_normalized: Optional[float] = Field(default=None, description="Normalized pitch X [0.0..1.0]")
    y_normalized: Optional[float] = Field(default=None, description="Normalized pitch Y [0.0..1.0]")
    # Mapping status
    mapping_status: MappingStatus = MappingStatus.unmapped
    mapping_confidence: Optional[float] = None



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
    spatial_analytics_path: Optional[str] = None
    events_path: Optional[str] = None
    match_context: Optional[Any] = None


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

    # Phase 2: Calibration & Mapping Summary
    calibration_status: Optional[str] = None
    reprojection_error: Optional[float] = None
    mapped_observations_count: Optional[int] = None
    mapping_coverage: Optional[float] = None



class JobResultResponse(BaseModel):
    job_id: str
    video_url: Optional[str] = None
    observations_url: Optional[str] = None
    pitch_diagram_url: Optional[str] = None
    spatial_analytics_url: Optional[str] = None
    events_url: Optional[str] = None
    summary: Optional[TrackingSummary] = None
    metadata: Optional[VideoMetadata] = None
    match_context: Optional[Any] = None
    spatial_analytics: Optional[Any] = None
    events_summary: Optional[Any] = None


class HealthResponse(BaseModel):
    status: str
    device: str
    model_ready: bool
    version: str
