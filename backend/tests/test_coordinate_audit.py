"""
Tests for Phase 2 & 6: Coordinate Quality Audit and Confidence Threshold verification.
"""
from __future__ import annotations

import pytest

from app.schemas.events import ConfidenceLevel
from app.services.coordinate_audit import CoordinateAuditService
from app.services.transition_detector import score_to_confidence_level


def test_confidence_level_threshold_boundaries():
    """Verify exact thresholds: score >= 0.75 is high, 0.50..0.74 is medium, < 0.50 is low."""
    assert score_to_confidence_level(1.0) == ConfidenceLevel.high
    assert score_to_confidence_level(0.80) == ConfidenceLevel.high
    assert score_to_confidence_level(0.75) == ConfidenceLevel.high

    # Crucial boundary: 0.7499 must NOT be high
    assert score_to_confidence_level(0.749) == ConfidenceLevel.medium
    assert score_to_confidence_level(0.74) == ConfidenceLevel.medium
    assert score_to_confidence_level(0.50) == ConfidenceLevel.medium

    # Boundary below medium
    assert score_to_confidence_level(0.499) == ConfidenceLevel.low
    assert score_to_confidence_level(0.10) == ConfidenceLevel.low
    assert score_to_confidence_level(0.0) == ConfidenceLevel.low



def test_coordinate_audit_metrics():
    """Verify coordinate audit correctly tallies counts, jumps, and speeds."""
    sample_obs = [
        # Frame 0
        {"frame_index": 0, "timestamp_seconds": 0.0, "track_id": 1, "object_class": "player", "pitch_x": 10.0, "pitch_y": 20.0, "mapping_status": "mapped", "reprojection_error": 0.2},
        {"frame_index": 0, "timestamp_seconds": 0.0, "track_id": 2, "object_class": "player", "pitch_x": 30.0, "pitch_y": 40.0, "mapping_status": "mapped", "reprojection_error": 0.2},
        # Frame 1: track 1 moves 0.5m (plausible), track 2 jumps 15m (implausible jump & speed)
        {"frame_index": 1, "timestamp_seconds": 0.04, "track_id": 1, "object_class": "player", "pitch_x": 10.5, "pitch_y": 20.0, "mapping_status": "mapped", "reprojection_error": 0.25},
        {"frame_index": 1, "timestamp_seconds": 0.04, "track_id": 2, "object_class": "player", "pitch_x": 45.0, "pitch_y": 40.0, "mapping_status": "mapped", "reprojection_error": 0.25},
        # Frame 2: unmapped observation
        {"frame_index": 2, "timestamp_seconds": 0.08, "track_id": 1, "object_class": "player", "pitch_x": None, "pitch_y": None, "mapping_status": "unmapped"},
        # Duplicate record for frame 0, track 1
        {"frame_index": 0, "timestamp_seconds": 0.0, "track_id": 1, "object_class": "player", "pitch_x": 10.0, "pitch_y": 20.0, "mapping_status": "mapped"},
    ]

    service = CoordinateAuditService()
    report = service.audit(sample_obs)

    assert report["total_observations"] == 6
    assert report["counts"]["mapped"] == 5
    assert report["counts"]["unmapped"] == 1
    assert report["duplicate_observations_count"] == 1
    assert report["consecutive_jumps_over_5m"] == 1
    assert report["implausible_speeds_count"] == 1
    assert report["tracks_with_jumps_count"] == 1
    assert report["track_jump_details"][0]["track_id"] == 2

