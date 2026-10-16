"""
Pydantic schemas for Match Context and Spatial Analytics (Phase 3).
"""
from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class AttackingDirection(str, Enum):
    """
    Direction a team attacks along the pitch length (X-axis in [0.0, 105.0] meters).
    - left_to_right: Attacking towards opponent goal at x=105m.
    - right_to_left: Attacking towards opponent goal at x=0m.
    - unknown: Attacking direction not configured or verified.
    """
    left_to_right = "left_to_right"
    right_to_left = "right_to_left"
    unknown = "unknown"


class CoordinateOrientation(str, Enum):
    """Canonical pitch coordinate system convention."""
    standard_pitch_105x68 = "standard_pitch_105x68"


class PitchThird(str, Enum):
    """
    Tactical pitch-third classification relative to attacking direction.
    """
    defensive = "defensive"
    middle = "middle"
    attacking = "attacking"
    unknown = "unknown"


class MatchContextConfig(BaseModel):
    """
    Match configuration defining teams, attacking directions, and analysis thresholds.
    Attacking direction must be explicitly supplied; never guessed.
    """
    team_a_name: str = Field(default="Team A", min_length=1, max_length=60)
    team_b_name: str = Field(default="Team B", min_length=1, max_length=60)
    team_a_direction: AttackingDirection = Field(
        default=AttackingDirection.left_to_right,
        description="Team A attacking direction (left_to_right, right_to_left, or unknown)",
    )
    team_b_direction: AttackingDirection = Field(
        default=AttackingDirection.right_to_left,
        description="Team B attacking direction (left_to_right, right_to_left, or unknown)",
    )
    coordinate_orientation: CoordinateOrientation = Field(
        default=CoordinateOrientation.standard_pitch_105x68,
        description="Canonical coordinate orientation",
    )
    # Analysis thresholds
    max_plausible_speed_mps: float = Field(
        default=12.5,
        gt=0.0,
        le=25.0,
        description="Maximum plausible running speed in m/s (~45 km/h)",
    )
    max_ball_speed_mps: float = Field(
        default=40.0,
        gt=0.0,
        le=60.0,
        description="Maximum plausible speed for the ball in m/s (~144 km/h)",
    )
    max_interpolation_interval_seconds: float = Field(
        default=1.0,
        gt=0.0,
        le=5.0,
        description="Maximum time gap between observations to compute displacement/speed",
    )
    min_displacement_meters: float = Field(
        default=0.2,
        ge=0.0,
        description="Threshold to ignore minor jitter in stationary tracks",
    )
    pitch_length_meters: float = Field(
        default=105.0,
        gt=50.0,
        le=150.0,
    )
    pitch_width_meters: float = Field(
        default=68.0,
        gt=30.0,
        le=100.0,
    )
    defensive_third_boundary_meters: float = Field(
        default=35.0,
        gt=0.0,
        description="Distance in meters from goal line for defensive third",
    )
    attacking_third_boundary_meters: float = Field(
        default=70.0,
        gt=0.0,
        description="Distance in meters from goal line for attacking third",
    )


class MappingQualitySummary(BaseModel):
    """Diagnostic metrics on pitch mapping reliability and coverage."""
    total_observations: int
    mapped_observations: int
    unmapped_observations: int
    out_of_bounds_observations: int
    coverage_ratio: float
    discontinuities_detected: int
    calibration_status: str
    mean_reprojection_error_meters: Optional[float] = None


class ThirdDistribution(BaseModel):
    """Percentage of valid observations spent in each tactical third."""
    defensive_pct: float = Field(ge=0.0, le=100.0)
    middle_pct: float = Field(ge=0.0, le=100.0)
    attacking_pct: float = Field(ge=0.0, le=100.0)
    unknown_pct: float = Field(default=0.0, ge=0.0, le=100.0)


class PlayerSpatialSummary(BaseModel):
    """Spatial metrics for a single tracked player."""
    track_id: int
    team: str
    observations_count: int
    mapped_observations_count: int
    mapping_ratio: float
    total_distance_meters: Optional[float] = None
    max_speed_mps: Optional[float] = None
    max_speed_kmh: Optional[float] = None
    average_speed_mps: Optional[float] = None
    forward_progression_meters: Optional[float] = None
    third_distribution: ThirdDistribution
    centroid_pitch_x: Optional[float] = None
    centroid_pitch_y: Optional[float] = None
    discontinuities_detected: int = 0


class TeamSpatialSummary(BaseModel):
    """Aggregate spatial metrics for a team."""
    team: str
    team_name: str
    attacking_direction: AttackingDirection
    active_player_tracks: int
    mapped_observations_count: int
    mapping_coverage_ratio: float
    average_centroid_x: Optional[float] = None
    average_centroid_y: Optional[float] = None
    third_distribution: ThirdDistribution
    total_forward_progression_meters: Optional[float] = None


class BallSpatialSummary(BaseModel):
    """Evidence-backed spatial metrics for the match ball."""
    detected_frames: int
    mapped_frames: int
    mapping_ratio: float
    total_distance_meters: Optional[float] = None
    max_speed_mps: Optional[float] = None
    max_speed_kmh: Optional[float] = None
    average_speed_mps: Optional[float] = None
    third_distribution: ThirdDistribution
    is_spatially_reliable: bool
    evidence_notes: str


class SpatialAnalyticsResult(BaseModel):
    """Complete spatial analytics result bundle."""
    job_id: str
    match_context: MatchContextConfig
    mapping_quality: MappingQualitySummary
    team_summaries: Dict[str, TeamSpatialSummary]
    player_summaries: List[PlayerSpatialSummary]
    ball_summary: Optional[BallSpatialSummary] = None
