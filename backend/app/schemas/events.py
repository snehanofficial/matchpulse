"""
Pydantic schemas for Attack Transition Finder (Phase 4).

Defines candidate attacking transition events, evidence bundles,
frame-by-frame team control estimates, and detection configuration.
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class EventType(str, Enum):
    """
    Candidate event types detected by MatchPulse.
    These are candidate tactical moments for video review,
    not ground-truth referee or tracking event guarantees.
    """
    candidate_control_change = "candidate_control_change"
    rapid_forward_progression = "rapid_forward_progression"
    attacking_third_entry = "attacking_third_entry"
    combined_attack_transition = "combined_attack_transition"


class ConfidenceLevel(str, Enum):
    """Binned confidence levels based on deterministic evidence score."""
    low = "low"
    medium = "medium"
    high = "high"


class ControlEstimate(BaseModel):
    """
    Likely team control estimate for a single video frame.

    Note: Player foot proximity to the ball is a heuristic indicator,
    not definitive proof of ball possession. Control is marked as 'unknown'
    whenever the ball is missing, mapping is unreliable, or proximity is ambiguous.
    """
    frame_index: int = Field(ge=0, description="Source frame index (0-indexed)")
    timestamp_seconds: float = Field(ge=0.0, description="Timestamp in seconds from video start")
    likely_team: str = Field(
        default="unknown",
        description="Estimated team in control ('team_a', 'team_b', or 'unknown')",
    )
    nearest_player_track_id: Optional[int] = Field(
        default=None,
        description="Track ID of the closest player to the ball, if detected",
    )
    nearest_player_team: Optional[str] = Field(
        default=None,
        description="Team label of the closest player ('team_a', 'team_b', 'unknown')",
    )
    distance_to_ball_meters: Optional[float] = Field(
        default=None,
        description="Ground distance in meters from player anchor to ball if pitch-mapped",
    )
    distance_to_ball_pixels: Optional[float] = Field(
        default=None,
        description="Pixel Euclidean distance from player anchor to ball",
    )
    ball_detected: bool = Field(default=False, description="Whether ball was detected in this frame")
    ball_mapped: bool = Field(default=False, description="Whether ball had valid pitch coordinates")
    confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Estimated confidence in the control assignment (0.0 = completely unknown)",
    )
    rule: str = Field(
        default="unknown",
        description="Rule or heuristic used to assign control",
    )
    is_ambiguous: bool = Field(
        default=False,
        description="True if opposing players are equidistant from the ball",
    )


class TransitionEvidence(BaseModel):
    """
    Transparent, verifiable evidence supporting a candidate transition event.
    Penalizes sparse observations, unmapped coordinates, and flickering control.
    """
    rule_name: str = Field(description="Primary detection rule triggered")
    valid_ball_ratio: float = Field(
        ge=0.0,
        le=1.0,
        description="Fraction of frames in the event window with a detected ball",
    )
    mapped_frame_ratio: float = Field(
        ge=0.0,
        le=1.0,
        description="Fraction of observations with valid canonical pitch mapping",
    )
    team_assignment_stability: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Consistency of team classification across tracked players",
    )
    control_before: str = Field(description="Likely team control preceding the transition")
    control_after: str = Field(description="Likely team control succeeding the transition")
    preceding_control_duration_seconds: Optional[float] = Field(
        default=None,
        description="Duration of stable control prior to the event",
    )
    succeeding_control_duration_seconds: Optional[float] = Field(
        default=None,
        description="Duration of sustained control following the event",
    )
    distance_ball_to_player_meters: Optional[float] = Field(
        default=None,
        description="Average ball-to-player distance during the transition in meters",
    )
    pitch_mapping_available: bool = Field(
        default=False,
        description="Whether tactical pitch coordinates were available",
    )
    contributing_signals: List[str] = Field(
        default_factory=list,
        description="List of specific heuristic signals that triggered this candidate",
    )
    warnings: List[str] = Field(
        default_factory=list,
        description="Caveats, data gaps, or uncertainties identified for this candidate",
    )


class AttackTransitionEvent(BaseModel):
    """
    A candidate attacking transition event with time boundaries,
    team association, spatial progression, and supporting evidence.
    """
    event_id: str = Field(description="Deterministic stable event ID (e.g., 'trans-001')")
    event_type: EventType = Field(description="Type of candidate transition")
    team: str = Field(
        description="Team associated with the attacking candidate ('team_a', 'team_b', 'unknown')",
    )
    team_name: str = Field(description="Human-readable configured team name")
    start_seconds: float = Field(ge=0.0, description="Start timestamp in seconds")
    peak_seconds: float = Field(ge=0.0, description="Peak moment timestamp in seconds")
    end_seconds: float = Field(ge=0.0, description="End timestamp in seconds")
    duration_seconds: float = Field(ge=0.0, description="Event duration in seconds (end - start)")
    start_frame: int = Field(ge=0, description="Source video start frame index")
    peak_frame: int = Field(ge=0, description="Source video peak frame index")
    end_frame: int = Field(ge=0, description="Source video end frame index")
    confidence_score: float = Field(
        ge=0.0,
        le=1.0,
        description="Deterministic heuristic confidence score (not a calibrated probability)",
    )
    confidence_level: ConfidenceLevel = Field(
        description="Binned confidence category (low, medium, high)",
    )
    mapping_quality: Optional[str] = Field(
        default=None,
        description="Quality level of pitch mapping during the event",
    )
    control_before: str = Field(
        default="unknown",
        description="Team control before event ('team_a', 'team_b', 'unknown')",
    )
    control_after: str = Field(
        default="unknown",
        description="Team control after event ('team_a', 'team_b', 'unknown')",
    )
    forward_progression_meters: Optional[float] = Field(
        default=None,
        description="Forward displacement towards opponent goal in meters, if pitch-mapped",
    )
    start_pitch_x: Optional[float] = Field(default=None, description="Start pitch X coordinate")
    end_pitch_x: Optional[float] = Field(default=None, description="End pitch X coordinate")
    third_before: Optional[str] = Field(
        default=None,
        description="Pitch third at start ('defensive', 'middle', 'attacking', 'unknown')",
    )
    third_after: Optional[str] = Field(
        default=None,
        description="Pitch third at end ('defensive', 'middle', 'attacking', 'unknown')",
    )
    evidence: TransitionEvidence = Field(description="Detailed evidence bundle")
    detection_thresholds: Dict[str, Any] = Field(
        default_factory=dict,
        description="Threshold parameters active during detection",
    )


class EventDetectionConfig(BaseModel):
    """
    Configurable parameters and thresholds for attack transition detection.
    """
    min_control_duration_seconds: float = Field(
        default=0.4,
        gt=0.0,
        le=5.0,
        description="Minimum duration in seconds to consider a team in stable control",
    )
    max_ball_player_distance_meters: float = Field(
        default=3.5,
        gt=0.5,
        le=10.0,
        description="Maximum ground distance in meters to associate ball with a player",
    )
    max_ball_player_distance_pixels: float = Field(
        default=120.0,
        gt=10.0,
        le=500.0,
        description="Pixel distance fallback when pitch coordinates are unmapped",
    )
    ambiguity_threshold_meters: float = Field(
        default=0.8,
        ge=0.0,
        description="Proximity difference threshold: if two opponents are closer than this, control is ambiguous",
    )
    min_forward_progression_meters: float = Field(
        default=8.0,
        gt=0.0,
        le=50.0,
        description="Minimum forward displacement in meters toward opponent goal for progression candidate",
    )
    max_progression_window_seconds: float = Field(
        default=4.0,
        gt=0.5,
        le=10.0,
        description="Maximum time window to evaluate forward progression",
    )
    min_progression_speed_mps: float = Field(
        default=2.5,
        gt=0.0,
        le=15.0,
        description="Minimum average speed in m/s during forward progression",
    )
    event_merge_window_seconds: float = Field(
        default=2.0,
        ge=0.0,
        le=10.0,
        description="Window to merge overlapping or immediately successive candidate events",
    )
    cooldown_seconds: float = Field(
        default=2.5,
        ge=0.0,
        le=10.0,
        description="Cooldown period between events of the same type for the same team",
    )
    min_event_confidence: float = Field(
        default=0.35,
        ge=0.0,
        le=1.0,
        description="Minimum score threshold to emit a candidate event",
    )


class EventDetectionSummary(BaseModel):
    """
    Aggregate summary of candidate attacking transition events for a job.
    """
    job_id: str
    total_events: int
    events_by_type: Dict[str, int]
    events_by_team: Dict[str, int]
    events_by_confidence: Dict[str, int]
    usable_ball_frame_pct: float
    mapping_coverage_pct: float
    events: List[AttackTransitionEvent]
    detection_config: EventDetectionConfig
