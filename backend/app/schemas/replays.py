from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field

from app.schemas.events import ConfidenceLevel, EventType


class ReplayStatus(str, Enum):
    queued = "queued"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class RadarStatus(str, Enum):
    rendered = "rendered"
    disabled = "disabled"
    unavailable = "unavailable"


class ReplayGenerateRequest(BaseModel):
    """
    Request payload to generate replays for one or more candidate events.
    """
    event_ids: List[str] = Field(
        min_length=1,
        description="One or more event IDs to generate replays for",
    )
    pre_roll_seconds: float = Field(
        default=3.0,
        ge=0.0,
        le=30.0,
        description="Seconds of footage to include before event start",
    )
    post_roll_seconds: float = Field(
        default=4.0,
        ge=0.0,
        le=30.0,
        description="Seconds of footage to include after event end",
    )
    include_radar: bool = Field(
        default=True,
        description="Whether to overlay tactical 2D pitch radar during playback",
    )


class ReplayMetadata(BaseModel):
    """
    Persisted metadata for an individual generated replay clip.
    """
    replay_id: str = Field(description="Unique stable replay ID")
    job_id: str = Field(description="Associated job ID")
    event_id: str = Field(description="Associated event ID")
    event_type: EventType = Field(description="Event classification type")
    team: str = Field(description="Team associated with transition ('team_a', 'team_b', 'unknown')")
    team_name: str = Field(description="Configured team name")
    confidence_score: float = Field(ge=0.0, le=1.0, description="Event confidence score")
    confidence_level: ConfidenceLevel = Field(description="Event confidence level (low, medium, high)")
    
    # Timestamps
    event_start_seconds: float = Field(ge=0.0, description="Original event start timestamp")
    event_peak_seconds: float = Field(ge=0.0, description="Original event peak timestamp")
    event_end_seconds: float = Field(ge=0.0, description="Original event end timestamp")
    requested_start_seconds: float = Field(ge=0.0, description="Requested start timestamp with pre-roll")
    requested_end_seconds: float = Field(ge=0.0, description="Requested end timestamp with post-roll")
    actual_start_seconds: float = Field(ge=0.0, description="Clamped actual start timestamp in video")
    actual_end_seconds: float = Field(ge=0.0, description="Clamped actual end timestamp in video")
    pre_roll_seconds: float = Field(ge=0.0, description="Configured pre-roll padding")
    post_roll_seconds: float = Field(ge=0.0, description="Configured post-roll padding")
    
    # Video properties
    source_duration_seconds: float = Field(ge=0.0, description="Duration of source video in seconds")
    clip_duration_seconds: float = Field(ge=0.0, description="Actual duration of generated replay clip")
    video_width: Optional[int] = Field(default=None, description="Width of replay video in pixels")
    video_height: Optional[int] = Field(default=None, description="Height of replay video in pixels")
    fps: Optional[float] = Field(default=None, description="Frame rate of replay video")
    file_size_bytes: int = Field(default=0, ge=0, description="File size of the MP4 in bytes")
    
    # Radar overlay metadata
    has_radar_overlay: bool = Field(default=False, description="Whether radar overlay was rendered")
    radar_status: RadarStatus = Field(default=RadarStatus.disabled, description="Radar render status")
    radar_notes: Optional[str] = Field(default=None, description="Notes on radar overlay or omission reason")
    
    # Execution & URLs
    status: ReplayStatus = Field(default=ReplayStatus.queued, description="Processing status")
    error_message: Optional[str] = Field(default=None, description="Error message if generation failed")
    video_url: str = Field(description="Relative API URL for inline video playback")
    download_url: str = Field(description="Relative API URL for file download")
    created_at: str = Field(description="ISO timestamp of creation")


class ReplayListResponse(BaseModel):
    """
    Response schema for listing replays for a job.
    """
    job_id: str
    total_replays: int
    replays: List[ReplayMetadata]


class ReplayDeleteResponse(BaseModel):
    """
    Response schema for replay deletion.
    """
    status: str
    replay_id: str
