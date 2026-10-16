"""
Deterministic unit tests for Phase 4: Attack Transition Finder.
Requires no GPU, neural weights, or live video decoding.
"""
from __future__ import annotations

import math
import pytest

from app.schemas.events import (
    AttackTransitionEvent,
    ConfidenceLevel,
    ControlEstimate,
    EventDetectionConfig,
    EventType,
    TransitionEvidence,
)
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
from app.services.control_estimator import ControlEstimator
from app.services.transition_detector import TransitionDetector
from app.services.event_aggregator import EventAggregator


def _make_player_obs(
    frame_idx: int,
    ts: float,
    track_id: int,
    team: str,
    pitch_x: float,
    pitch_y: float,
    pixel_x: float = 500.0,
    pixel_y: float = 500.0,
    mapped: bool = True,
) -> dict:
    return {
        "frame_index": frame_idx,
        "timestamp_seconds": ts,
        "object_class": "player",
        "track_id": track_id,
        "team": team,
        "bbox": {"x1": pixel_x - 15, "y1": pixel_y - 40, "x2": pixel_x + 15, "y2": pixel_y},
        "pitch_x": pitch_x if mapped else None,
        "pitch_y": pitch_y if mapped else None,
        "mapping_status": "mapped" if mapped else "unmapped",
        "confidence": 0.90,
    }


def _make_ball_obs(
    frame_idx: int,
    ts: float,
    pitch_x: float,
    pitch_y: float,
    pixel_x: float = 500.0,
    pixel_y: float = 500.0,
    mapped: bool = True,
) -> dict:
    return {
        "frame_index": frame_idx,
        "timestamp_seconds": ts,
        "object_class": "ball",
        "track_id": None,
        "team": "unknown",
        "bbox": {"x1": pixel_x - 5, "y1": pixel_y - 5, "x2": pixel_x + 5, "y2": pixel_y + 5},
        "pitch_x": pitch_x if mapped else None,
        "pitch_y": pitch_y if mapped else None,
        "mapping_status": "mapped" if mapped else "unmapped",
        "confidence": 0.85,
    }


# ── Control Estimation Tests ─────────────────────────────────────────────────

def test_control_estimator_missing_ball():
    """When ball is unobserved, likely control must be 'unknown' with 0 confidence."""
    estimator = ControlEstimator()
    player = _make_player_obs(0, 0.0, 1, "team_a", 50.0, 30.0)
    est = estimator.estimate_frame_raw(0, 0.0, None, [player])

    assert est.likely_team == "unknown"
    assert est.ball_detected is False
    assert est.confidence == 0.0
    assert est.rule == "ball_unobserved"


def test_control_estimator_clear_proximity():
    """Ball within 1.0m of Team A player should result in provisional Team A control."""
    estimator = ControlEstimator()
    ball = _make_ball_obs(0, 0.0, 50.0, 30.0)
    p_a = _make_player_obs(0, 0.0, 1, "team_a", 50.5, 30.5)  # ~0.7m away
    p_b = _make_player_obs(0, 0.0, 2, "team_b", 60.0, 30.0)  # 10m away

    est = estimator.estimate_frame_raw(0, 0.0, ball, [p_a, p_b])
    assert est.likely_team == "team_a"
    assert est.nearest_player_track_id == 1
    assert est.distance_to_ball_meters is not None
    assert est.distance_to_ball_meters < 1.0
    assert est.is_ambiguous is False
    assert est.confidence >= 0.70


def test_control_estimator_loose_ball_distance_exceeded():
    """Ball further than max_ball_player_distance (3.5m) should yield 'unknown' loose ball."""
    estimator = ControlEstimator(EventDetectionConfig(max_ball_player_distance_meters=3.5))
    ball = _make_ball_obs(0, 0.0, 50.0, 30.0)
    p_a = _make_player_obs(0, 0.0, 1, "team_a", 55.0, 30.0)  # 5.0m away

    est = estimator.estimate_frame_raw(0, 0.0, ball, [p_a])
    assert est.likely_team == "unknown"
    assert est.rule == "distance_exceeded_loose_ball"


def test_control_estimator_ambiguous_opposing_proximity():
    """When players from opposing teams are equidistant to ball, mark ambiguous."""
    estimator = ControlEstimator(EventDetectionConfig(ambiguity_threshold_meters=0.8))
    ball = _make_ball_obs(0, 0.0, 50.0, 30.0)
    p_a = _make_player_obs(0, 0.0, 1, "team_a", 51.0, 30.0)  # 1.0m away
    p_b = _make_player_obs(0, 0.0, 2, "team_b", 51.3, 30.0)  # 1.3m away (<0.8m margin)

    est = estimator.estimate_frame_raw(0, 0.0, ball, [p_a, p_b])
    assert est.likely_team == "unknown"
    assert est.is_ambiguous is True
    assert est.rule == "contested_proximity_ambiguous"


def test_control_estimator_unclassified_team_player():
    """If nearest player has unknown team, control must remain 'unknown'."""
    estimator = ControlEstimator()
    ball = _make_ball_obs(0, 0.0, 50.0, 30.0)
    p_unk = _make_player_obs(0, 0.0, 1, "unknown", 50.5, 30.0)

    est = estimator.estimate_frame_raw(0, 0.0, ball, [p_unk])
    assert est.likely_team == "unknown"
    assert est.rule == "player_team_unclassified"


def test_control_estimator_unmapped_pixel_fallback():
    """When pitch coordinates are unmapped, fallback to pixel distance."""
    estimator = ControlEstimator(EventDetectionConfig(max_ball_player_distance_pixels=120.0))
    ball = _make_ball_obs(0, 0.0, 0.0, 0.0, pixel_x=200.0, pixel_y=200.0, mapped=False)
    p_a = _make_player_obs(0, 0.0, 1, "team_a", 0.0, 0.0, pixel_x=220.0, pixel_y=220.0, mapped=False)

    est = estimator.estimate_frame_raw(0, 0.0, ball, [p_a])
    assert est.likely_team == "team_a"
    assert est.ball_mapped is False
    assert est.distance_to_ball_pixels is not None
    assert est.distance_to_ball_pixels < 50.0
    assert est.rule == "player_proximity_unmapped"


def test_control_estimator_temporal_smoothing_bridges_brief_dropout():
    """A brief 1-frame ball drop (<=0.12s) within stable control of Team A is smoothed."""
    estimator = ControlEstimator(EventDetectionConfig(min_control_duration_seconds=0.4))
    obs: list[dict] = []

    # 20 frames of Team A control (dt=0.04s, total 0.8s)
    for i in range(20):
        ts = round(i * 0.04, 2)
        obs.append(_make_player_obs(i, ts, 1, "team_a", 50.0, 30.0))
        # Frame 14 (at 0.56s): ball momentarily unobserved for 1 frame
        if i != 14:
            obs.append(_make_ball_obs(i, ts, 50.2, 30.0))

    smoothed = estimator.estimate_sequence(obs)
    assert len(smoothed) == 20
    # Frame 14 should be smoothed/bridged to team_a
    assert smoothed[14].likely_team == "team_a"
    assert "smoothed" in smoothed[14].rule


# ── Transition Detection Tests ───────────────────────────────────────────────

def test_detect_candidate_control_change():
    """Detect sustained shift from Team A to Team B control."""
    config = EventDetectionConfig(min_control_duration_seconds=0.4)
    detector = TransitionDetector(config=config)

    estimates: list[ControlEstimate] = []
    # 15 frames Team A (0.6s)
    for i in range(15):
        estimates.append(
            ControlEstimate(
                frame_index=i,
                timestamp_seconds=round(i * 0.04, 2),
                likely_team="team_a",
                confidence=0.8,
                ball_detected=True,
                ball_mapped=True,
                rule="player_proximity_mapped",
            )
        )
    # 15 frames Team B (0.6s)
    for i in range(15, 30):
        estimates.append(
            ControlEstimate(
                frame_index=i,
                timestamp_seconds=round(i * 0.04, 2),
                likely_team="team_b",
                confidence=0.8,
                ball_detected=True,
                ball_mapped=True,
                rule="player_proximity_mapped",
            )
        )

    events = detector.detect_candidate_control_changes(estimates)
    assert len(events) == 1
    ev = events[0]
    assert ev.event_type == EventType.candidate_control_change
    assert ev.team == "team_b"
    assert ev.control_before == "team_a"
    assert ev.control_after == "team_b"
    assert ev.confidence_level in (ConfidenceLevel.medium, ConfidenceLevel.high)
    assert ev.peak_frame == 15


def test_brief_flicker_does_not_trigger_control_change():
    """A brief switch under min_control_duration should not produce a control change event."""
    config = EventDetectionConfig(min_control_duration_seconds=0.5)
    detector = TransitionDetector(config=config)

    estimates: list[ControlEstimate] = []
    # 15 frames Team A (0.6s)
    for i in range(15):
        estimates.append(
            ControlEstimate(
                frame_index=i,
                timestamp_seconds=round(i * 0.04, 2),
                likely_team="team_a",
                confidence=0.8,
                ball_detected=True,
                ball_mapped=True,
            )
        )
    # Only 3 frames Team B (0.12s < 0.5s threshold)
    for i in range(15, 18):
        estimates.append(
            ControlEstimate(
                frame_index=i,
                timestamp_seconds=round(i * 0.04, 2),
                likely_team="team_b",
                confidence=0.8,
                ball_detected=True,
                ball_mapped=True,
            )
        )
    # Back to Team A
    for i in range(18, 30):
        estimates.append(
            ControlEstimate(
                frame_index=i,
                timestamp_seconds=round(i * 0.04, 2),
                likely_team="team_a",
                confidence=0.8,
                ball_detected=True,
                ball_mapped=True,
            )
        )

    events = detector.detect_candidate_control_changes(estimates)
    assert len(events) == 0


def test_detect_forward_progression_both_directions():
    """Test forward progression towards opponent goal for both left-to-right and right-to-left."""
    # Scenario 1: Team A attacking left-to-right (x increases towards 105m)
    context_lr = MatchContextConfig(
        team_a_direction=AttackingDirection.left_to_right,
        team_b_direction=AttackingDirection.right_to_left,
    )
    detector_lr = TransitionDetector(
        config=EventDetectionConfig(min_forward_progression_meters=8.0),
        context=context_lr,
    )

    obs_lr: list[dict] = []
    ctrl_lr: list[ControlEstimate] = []
    for i in range(15):
        ts = round(i * 0.1, 2)
        # Moves from x=30m to x=45m (+15m forward)
        px = 30.0 + (i * 1.0)
        obs_lr.append(_make_ball_obs(i, ts, px, 34.0))
        ctrl_lr.append(
            ControlEstimate(
                frame_index=i,
                timestamp_seconds=ts,
                likely_team="team_a",
                ball_detected=True,
                ball_mapped=True,
            )
        )

    events_lr = detector_lr.detect_forward_progression(obs_lr, ctrl_lr)
    assert len(events_lr) >= 1
    assert any(e.team == "team_a" and (e.forward_progression_meters or 0) >= 8.0 for e in events_lr)

    # Scenario 2: Team B attacking right-to-left (x decreases towards 0m)
    context_rl = MatchContextConfig(
        team_a_direction=AttackingDirection.left_to_right,
        team_b_direction=AttackingDirection.right_to_left,
    )
    detector_rl = TransitionDetector(
        config=EventDetectionConfig(min_forward_progression_meters=8.0),
        context=context_rl,
    )
    obs_rl: list[dict] = []
    ctrl_rl: list[ControlEstimate] = []
    for i in range(15):
        ts = round(i * 0.1, 2)
        # Moves from x=75m to x=60m (-15m in canonical x = +15m forward for team_b)
        px = 75.0 - (i * 1.0)
        obs_rl.append(_make_ball_obs(i, ts, px, 34.0))
        ctrl_rl.append(
            ControlEstimate(
                frame_index=i,
                timestamp_seconds=ts,
                likely_team="team_b",
                ball_detected=True,
                ball_mapped=True,
            )
        )

    events_rl = detector_rl.detect_forward_progression(obs_rl, ctrl_rl)
    assert len(events_rl) >= 1
    assert any(e.team == "team_b" and (e.forward_progression_meters or 0) >= 8.0 for e in events_rl)


def test_forward_progression_disabled_without_pitch_mapping():
    """Unmapped ball observations cannot produce valid forward progression."""
    context = MatchContextConfig(team_a_direction=AttackingDirection.left_to_right)
    detector = TransitionDetector(context=context)

    obs_unmapped: list[dict] = []
    ctrl: list[ControlEstimate] = []
    for i in range(15):
        ts = round(i * 0.1, 2)
        obs_unmapped.append(_make_ball_obs(i, ts, 0.0, 0.0, mapped=False))
        ctrl.append(
            ControlEstimate(
                frame_index=i,
                timestamp_seconds=ts,
                likely_team="team_a",
                ball_detected=True,
                ball_mapped=False,
            )
        )

    events = detector.detect_forward_progression(obs_unmapped, ctrl)
    assert len(events) == 0


def test_detect_attacking_third_entry():
    """Detect ball entering attacking third across boundary (>70m for left-to-right)."""
    context = MatchContextConfig(
        team_a_direction=AttackingDirection.left_to_right,
        attacking_third_boundary_meters=70.0,
    )
    detector = TransitionDetector(context=context)

    obs: list[dict] = []
    ctrl: list[ControlEstimate] = []
    # Frame 0: in middle third (64m)
    obs.append(_make_ball_obs(0, 0.0, 64.0, 34.0))
    ctrl.append(ControlEstimate(frame_index=0, timestamp_seconds=0.0, likely_team="team_a", ball_detected=True, ball_mapped=True))
    # Frame 1: in middle third (68m)
    obs.append(_make_ball_obs(1, 0.1, 68.0, 34.0))
    ctrl.append(ControlEstimate(frame_index=1, timestamp_seconds=0.1, likely_team="team_a", ball_detected=True, ball_mapped=True))
    # Frame 2: crosses into attacking third (72m)
    obs.append(_make_ball_obs(2, 0.2, 72.0, 34.0))
    ctrl.append(ControlEstimate(frame_index=2, timestamp_seconds=0.2, likely_team="team_a", ball_detected=True, ball_mapped=True))

    entries = detector.detect_attacking_third_entries(obs, ctrl)
    assert len(entries) == 1
    e = entries[0]
    assert e.event_type == EventType.attacking_third_entry
    assert e.team == "team_a"
    assert e.third_before == "middle"
    assert e.third_after == "attacking"


# ── Aggregation & Deduplication Tests ────────────────────────────────────────

def test_aggregator_synthesizes_combined_transition():
    """When control change coincides with forward progression, combine into high-confidence candidate."""
    aggregator = EventAggregator()

    c_ev = AttackTransitionEvent(
        event_id="c1",
        event_type=EventType.candidate_control_change,
        team="team_b",
        team_name="Chelsea",
        start_seconds=10.0,
        peak_seconds=11.0,
        end_seconds=12.0,
        duration_seconds=2.0,
        start_frame=250,
        peak_frame=275,
        end_frame=300,
        confidence_score=0.65,
        confidence_level=ConfidenceLevel.medium,
        control_before="team_a",
        control_after="team_b",
        evidence=TransitionEvidence(
            rule_name="sustained_control_change",
            valid_ball_ratio=0.9,
            mapped_frame_ratio=1.0,
            control_before="team_a",
            control_after="team_b",
        ),
    )

    p_ev = AttackTransitionEvent(
        event_id="p1",
        event_type=EventType.rapid_forward_progression,
        team="team_b",
        team_name="Chelsea",
        start_seconds=11.2,
        peak_seconds=12.5,
        end_seconds=13.5,
        duration_seconds=2.3,
        start_frame=280,
        peak_frame=312,
        end_frame=337,
        confidence_score=0.70,
        confidence_level=ConfidenceLevel.high,
        forward_progression_meters=14.5,
        evidence=TransitionEvidence(
            rule_name="forward_progression",
            valid_ball_ratio=1.0,
            mapped_frame_ratio=1.0,
            control_before="team_b",
            control_after="team_b",
        ),
    )

    summary = aggregator.aggregate_and_deduplicate([c_ev, p_ev], job_id="test-job")
    assert summary.total_events == 1
    comb = summary.events[0]
    assert comb.event_type == EventType.combined_attack_transition
    assert comb.team == "team_b"
    assert comb.forward_progression_meters == 14.5
    assert comb.confidence_score > 0.75
    assert comb.confidence_level == ConfidenceLevel.high
    assert "candidate_control_change" in comb.evidence.contributing_signals
    assert "rapid_forward_progression" in comb.evidence.contributing_signals
    assert comb.event_id == "event-001"


def test_aggregator_deduplicates_overlapping_events():
    """Overlapping events of same type and team are merged into a single event."""
    aggregator = EventAggregator(EventDetectionConfig(event_merge_window_seconds=1.5))

    ev1 = AttackTransitionEvent(
        event_id="e1",
        event_type=EventType.rapid_forward_progression,
        team="team_a",
        team_name="Arsenal",
        start_seconds=5.0,
        peak_seconds=6.0,
        end_seconds=7.0,
        duration_seconds=2.0,
        start_frame=125,
        peak_frame=150,
        end_frame=175,
        confidence_score=0.60,
        confidence_level=ConfidenceLevel.medium,
        forward_progression_meters=9.0,
        evidence=TransitionEvidence(
            rule_name="progression",
            valid_ball_ratio=1.0,
            mapped_frame_ratio=1.0,
            control_before="team_a",
            control_after="team_a",
        ),
    )

    # ev2 overlaps with ev1
    ev2 = AttackTransitionEvent(
        event_id="e2",
        event_type=EventType.rapid_forward_progression,
        team="team_a",
        team_name="Arsenal",
        start_seconds=6.5,
        peak_seconds=7.5,
        end_seconds=8.5,
        duration_seconds=2.0,
        start_frame=162,
        peak_frame=187,
        end_frame=212,
        confidence_score=0.75,
        confidence_level=ConfidenceLevel.high,
        forward_progression_meters=12.0,
        evidence=TransitionEvidence(
            rule_name="progression",
            valid_ball_ratio=1.0,
            mapped_frame_ratio=1.0,
            control_before="team_a",
            control_after="team_a",
        ),
    )

    summary = aggregator.aggregate_and_deduplicate([ev1, ev2], job_id="test-job")
    assert summary.total_events == 1
    m = summary.events[0]
    assert m.start_seconds == 5.0
    assert m.end_seconds == 8.5
    assert m.forward_progression_meters == 12.0
    assert m.confidence_score == 0.75
    assert m.event_id == "event-001"
