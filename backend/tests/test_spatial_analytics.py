"""
Unit tests for Match Context and Spatial Analytics (Phase 3).
Fully deterministic — requires no GPU or model weights.
"""
from __future__ import annotations

import math
import pytest

from app.schemas.spatial import (
    AttackingDirection,
    MatchContextConfig,
    PitchThird,
)
from app.schemas.tracking import (
    BoundingBox,
    MappingStatus,
    ObjectClass,
    TeamLabel,
    TrackObservation,
)
from app.services.spatial_analytics import (
    SpatialAnalyticsEngine,
    calculate_third_distribution,
    classify_pitch_third,
    compute_displacement,
    compute_forward_progression,
    compute_speed,
)


# ── Direction & Thirds Classification Tests ───────────────────────────────────

def test_pitch_third_classification_left_to_right():
    """When attacking left-to-right (towards x=105m): [0..35] is def, [35..70] mid, [70..105] att."""
    dir_lr = AttackingDirection.left_to_right
    assert classify_pitch_third(15.0, dir_lr) == PitchThird.defensive
    assert classify_pitch_third(34.9, dir_lr) == PitchThird.defensive
    assert classify_pitch_third(35.0, dir_lr) == PitchThird.middle
    assert classify_pitch_third(52.5, dir_lr) == PitchThird.middle
    assert classify_pitch_third(70.0, dir_lr) == PitchThird.middle
    assert classify_pitch_third(70.1, dir_lr) == PitchThird.attacking
    assert classify_pitch_third(95.0, dir_lr) == PitchThird.attacking


def test_pitch_third_classification_right_to_left():
    """When attacking right-to-left (towards x=0m): [70..105] is def, [35..70] mid, [0..35] att."""
    dir_rl = AttackingDirection.right_to_left
    assert classify_pitch_third(95.0, dir_rl) == PitchThird.defensive
    assert classify_pitch_third(70.1, dir_rl) == PitchThird.defensive
    assert classify_pitch_third(70.0, dir_rl) == PitchThird.middle
    assert classify_pitch_third(50.0, dir_rl) == PitchThird.middle
    assert classify_pitch_third(35.0, dir_rl) == PitchThird.middle
    assert classify_pitch_third(34.9, dir_rl) == PitchThird.attacking
    assert classify_pitch_third(10.0, dir_rl) == PitchThird.attacking


def test_pitch_third_classification_unknown_direction_and_none():
    """If attacking direction is unknown or coordinate is missing, return unknown third."""
    assert classify_pitch_third(52.5, AttackingDirection.unknown) == PitchThird.unknown
    assert classify_pitch_third(None, AttackingDirection.left_to_right) == PitchThird.unknown
    assert classify_pitch_third(float("nan"), AttackingDirection.left_to_right) == PitchThird.unknown


def test_third_distribution_calculation():
    """Verify third distribution percentage calculation."""
    thirds = [PitchThird.defensive, PitchThird.defensive, PitchThird.middle, PitchThird.attacking]
    dist = calculate_third_distribution(thirds)
    assert dist.defensive_pct == 50.0
    assert dist.middle_pct == 25.0
    assert dist.attacking_pct == 25.0
    assert dist.unknown_pct == 0.0

    empty_dist = calculate_third_distribution([])
    assert empty_dist.unknown_pct == 100.0


# ── Displacement & Speed Tests ────────────────────────────────────────────────

def test_displacement_calculation():
    """Verify Euclidean displacement between valid coordinates."""
    p1 = (10.0, 20.0)
    p2 = (13.0, 24.0)  # 3-4-5 triangle
    dist = compute_displacement(p1, p2)
    assert math.isclose(dist, 5.0, abs_tol=1e-5)


def test_speed_calculation_valid_and_implausible():
    """Speed should calculate correctly and reject implausible human running speeds."""
    # 5 meters in 1.0s = 5.0 m/s (valid human running speed)
    speed = compute_speed(5.0, 1.0, max_plausible_speed=12.5)
    assert speed is not None
    assert math.isclose(speed, 5.0, abs_tol=1e-3)

    # 25 meters in 1.0s = 25.0 m/s (exceeds human limit of 12.5 m/s, indicates teleportation/jump)
    implausible = compute_speed(25.0, 1.0, max_plausible_speed=12.5)
    assert implausible is None

    # Zero or negative dt
    assert compute_speed(5.0, 0.0) is None
    assert compute_speed(5.0, -0.5) is None


# ── Forward Progression Tests ─────────────────────────────────────────────────

def test_forward_progression_left_to_right():
    """Moving towards x=105m yields positive progression; retreating yields negative."""
    dir_lr = AttackingDirection.left_to_right
    # Moving from x=20m to x=35m: +15m forward
    assert math.isclose(compute_forward_progression(20.0, 35.0, dir_lr), 15.0)
    # Moving backwards from x=50m to x=40m: -10m
    assert math.isclose(compute_forward_progression(50.0, 40.0, dir_lr), -10.0)


def test_forward_progression_right_to_left():
    """Moving towards x=0m yields positive progression; retreating yields negative."""
    dir_rl = AttackingDirection.right_to_left
    # Moving from x=80m to x=65m: +15m forward towards goal at 0
    assert math.isclose(compute_forward_progression(80.0, 65.0, dir_rl), 15.0)
    # Moving backwards from x=40m to x=55m: -15m
    assert math.isclose(compute_forward_progression(40.0, 55.0, dir_rl), -15.0)


def test_forward_progression_unknown_direction():
    """If attacking direction is unknown, progression must be None (never guess)."""
    assert compute_forward_progression(20.0, 40.0, AttackingDirection.unknown) is None


# ── Trajectory Analytics Engine Tests ──────────────────────────────────────────

def _make_obs(
    frame: int,
    ts: float,
    track_id: int | None,
    cls_name: str,
    team: str,
    pitch_x: float | None,
    pitch_y: float | None,
    status: MappingStatus = MappingStatus.mapped,
) -> dict:
    return {
        "frame_index": frame,
        "timestamp_seconds": ts,
        "track_id": track_id,
        "object_class": cls_name,
        "team": team,
        "bbox": {"x1": 100, "y1": 100, "x2": 150, "y2": 200},
        "confidence": 0.9,
        "footpoint_x": 125,
        "footpoint_y": 200,
        "pitch_x": pitch_x,
        "pitch_y": pitch_y,
        "mapping_status": status.value,
    }


def test_analytics_engine_tracks_player_trajectory():
    """Verify player distance, speed, and progression accumulation over valid observations."""
    context = MatchContextConfig(
        team_a_name="Arsenal",
        team_b_name="Chelsea",
        team_a_direction=AttackingDirection.left_to_right,
        team_b_direction=AttackingDirection.right_to_left,
    )
    engine = SpatialAnalyticsEngine(context=context)

    # Player 1 (Team A) moving from x=20, y=34 to x=35, y=34 over 3 seconds (5m per second)
    obs = [
        _make_obs(0, 0.0, 1, "player", "team_a", 20.0, 34.0),
        _make_obs(25, 1.0, 1, "player", "team_a", 25.0, 34.0),
        _make_obs(50, 2.0, 1, "player", "team_a", 30.0, 34.0),
        _make_obs(75, 3.0, 1, "player", "team_a", 35.0, 34.0),
    ]

    res = engine.analyze(obs, job_id="test_job")
    assert len(res.player_summaries) == 1
    p1 = res.player_summaries[0]
    assert p1.track_id == 1
    assert p1.team == "team_a"
    assert math.isclose(p1.total_distance_meters, 15.0, abs_tol=0.1)
    assert math.isclose(p1.forward_progression_meters, 15.0, abs_tol=0.1)
    assert math.isclose(p1.average_speed_mps, 5.0, abs_tol=0.1)
    assert math.isclose(p1.max_speed_mps, 5.0, abs_tol=0.1)
    assert math.isclose(p1.centroid_pitch_x, 27.5, abs_tol=0.1)
    assert p1.discontinuities_detected == 0


def test_analytics_engine_rejects_discontinuities_and_large_gaps():
    """Discontinuities (speed > max_plausible) and long gaps must not produce false metrics."""
    context = MatchContextConfig(
        team_a_direction=AttackingDirection.left_to_right,
        max_plausible_speed_mps=12.5,
        max_interpolation_interval_seconds=1.0,
    )
    engine = SpatialAnalyticsEngine(context=context)

    obs = [
        # Normal step: 2m in 0.5s -> 4 m/s (valid)
        _make_obs(0, 0.0, 2, "player", "team_a", 10.0, 20.0),
        _make_obs(12, 0.5, 2, "player", "team_a", 12.0, 20.0),
        # Teleportation jump: from x=12 to x=50 in 0.5s -> 38 / 0.5 = 76 m/s (discontinuity!)
        _make_obs(25, 1.0, 2, "player", "team_a", 50.0, 20.0),
        # Long gap: from t=1.0s to t=10.0s (dt = 9.0s > 1.0s max interval)
        _make_obs(250, 10.0, 2, "player", "team_a", 55.0, 20.0),
    ]

    res = engine.analyze(obs, job_id="test_discontinuity")
    p2 = res.player_summaries[0]
    assert p2.discontinuities_detected == 1
    # Only the first 2m step should be counted in total_distance_meters!
    assert math.isclose(p2.total_distance_meters, 2.0, abs_tol=0.1)
    # The jump (38m) and the gap (5m) should NOT be added
    assert res.mapping_quality.discontinuities_detected == 1


def test_analytics_engine_preserves_unmapped_state():
    """Observations with unmapped or out_of_bounds status must not produce metrics."""
    engine = SpatialAnalyticsEngine()

    obs = [
        _make_obs(0, 0.0, 3, "player", "team_a", 20.0, 30.0, MappingStatus.mapped),
        _make_obs(25, 1.0, 3, "player", "team_a", None, None, MappingStatus.unmapped),
        _make_obs(50, 2.0, 3, "player", "team_a", 120.0, 80.0, MappingStatus.out_of_bounds),
    ]

    res = engine.analyze(obs, job_id="test_unmapped")
    assert res.mapping_quality.mapped_observations == 1
    assert res.mapping_quality.unmapped_observations == 1
    assert res.mapping_quality.out_of_bounds_observations == 1
    p3 = res.player_summaries[0]
    assert p3.mapped_observations_count == 1
    # Cannot calculate distance with only 1 mapped observation
    assert p3.total_distance_meters == 0.0
    assert p3.average_speed_mps is None


def test_analytics_engine_ball_movement_evidence():
    """Ball movement metrics are only computed when evidence supports it."""
    engine = SpatialAnalyticsEngine()

    # 3 frames of mapped ball detections
    obs = [
        _make_obs(0, 0.0, None, "ball", "unknown", 50.0, 34.0),
        _make_obs(5, 0.2, None, "ball", "unknown", 52.0, 34.0),
        _make_obs(10, 0.4, None, "ball", "unknown", 55.0, 34.0),
    ]

    res = engine.analyze(obs, job_id="test_ball")
    assert res.ball_summary is not None
    assert res.ball_summary.detected_frames == 3
    assert res.ball_summary.mapped_frames == 3
    assert math.isclose(res.ball_summary.total_distance_meters, 5.0, abs_tol=0.1)
    assert res.ball_summary.max_speed_mps is not None


def test_analytics_engine_team_summaries_and_progression():
    """Verify team aggregation with opposing directions."""
    context = MatchContextConfig(
        team_a_name="Red Devils",
        team_b_name="Sky Blues",
        team_a_direction=AttackingDirection.left_to_right,
        team_b_direction=AttackingDirection.right_to_left,
    )
    engine = SpatialAnalyticsEngine(context=context)

    obs = [
        # Team A player moving forward from 20m to 30m (+10m)
        _make_obs(0, 0.0, 10, "player", "team_a", 20.0, 34.0),
        _make_obs(25, 1.0, 10, "player", "team_a", 30.0, 34.0),
        # Team B player moving forward from 80m to 70m (+10m towards 0)
        _make_obs(0, 0.0, 20, "player", "team_b", 80.0, 34.0),
        _make_obs(25, 1.0, 20, "player", "team_b", 70.0, 34.0),
    ]

    res = engine.analyze(obs, job_id="test_teams")
    t_a = res.team_summaries["team_a"]
    t_b = res.team_summaries["team_b"]

    assert t_a.team_name == "Red Devils"
    assert t_a.attacking_direction == AttackingDirection.left_to_right
    assert math.isclose(t_a.total_forward_progression_meters, 10.0, abs_tol=0.1)

    assert t_b.team_name == "Sky Blues"
    assert t_b.attacking_direction == AttackingDirection.right_to_left
    assert math.isclose(t_b.total_forward_progression_meters, 10.0, abs_tol=0.1)
