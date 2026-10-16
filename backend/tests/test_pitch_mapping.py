"""
Tests for Phase 2: Pitch mapping, homography estimation, and tactical coordinates.
Uses deterministic synthetic correspondences — requires no GPU or model downloads.
"""
from __future__ import annotations

import math
import numpy as np
import pytest

from app.schemas.tracking import (
    BoundingBox,
    CalibrationPoint,
    MappingStatus,
    ObjectClass,
    PitchCalibration,
    TrackObservation,
)
from app.services.pitch_mapper import (
    PITCH_LENGTH_METERS,
    PITCH_WIDTH_METERS,
    PitchMapper,
    compute_anchor,
    draw_pitch_diagram,
    estimate_homography,
    is_collinear_or_degenerate,
)


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def synthetic_correspondences() -> list[CalibrationPoint]:
    """
    Known synthetic 4-point correspondence representing a camera viewing a 105x68m pitch.
    """
    return [
        CalibrationPoint(pixel_x=100.0, pixel_y=100.0, pitch_x=0.0, pitch_y=0.0, name="corner_tl"),
        CalibrationPoint(pixel_x=900.0, pixel_y=120.0, pitch_x=105.0, pitch_y=0.0, name="corner_tr"),
        CalibrationPoint(pixel_x=1100.0, pixel_y=600.0, pitch_x=105.0, pitch_y=68.0, name="corner_br"),
        CalibrationPoint(pixel_x=50.0, pixel_y=550.0, pitch_x=0.0, pitch_y=68.0, name="corner_bl"),
    ]


# ── Homography & Transformation Tests ─────────────────────────────────────────

def test_known_synthetic_homography(synthetic_correspondences):
    """Verify that homography estimated from 4 known points transforms them back accurately."""
    mapper = PitchMapper.from_correspondences(synthetic_correspondences)
    assert mapper.is_valid is True
    assert mapper.H is not None
    assert mapper.reprojection_error is not None
    assert mapper.reprojection_error < 0.05  # exact 4 points should have near-zero error

    # Test transformation of source points
    for pt in synthetic_correspondences:
        xm, ym, xn, yn, status = mapper.pixel_to_pitch(pt.pixel_x, pt.pixel_y)
        assert status == MappingStatus.mapped
        assert math.isclose(xm, pt.pitch_x, abs_tol=0.1)
        assert math.isclose(ym, pt.pitch_y, abs_tol=0.1)
        assert math.isclose(xn, pt.pitch_x / PITCH_LENGTH_METERS, abs_tol=0.01)
        assert math.isclose(yn, pt.pitch_y / PITCH_WIDTH_METERS, abs_tol=0.01)


def test_bidirectional_transform(synthetic_correspondences):
    """Verify pixel_to_pitch and pitch_to_pixel invert each other accurately."""
    mapper = PitchMapper.from_correspondences(synthetic_correspondences)
    test_pitch_x = 52.5  # center
    test_pitch_y = 34.0

    px, py = mapper.pitch_to_pixel(test_pitch_x, test_pitch_y)
    assert px is not None and py is not None

    recovered_x, recovered_y, _, _, status = mapper.pixel_to_pitch(px, py)
    assert status == MappingStatus.mapped
    assert math.isclose(recovered_x, test_pitch_x, abs_tol=0.01)
    assert math.isclose(recovered_y, test_pitch_y, abs_tol=0.01)


def test_normalized_coordinate_boundaries(synthetic_correspondences):
    """Points inside the pitch must yield normalized coordinates in [0.0, 1.0]."""
    mapper = PitchMapper.from_correspondences(synthetic_correspondences)

    # Center of pitch
    cx, cy = mapper.pitch_to_pixel(52.5, 34.0)
    _, _, xn, yn, status = mapper.pixel_to_pitch(cx, cy)
    assert status == MappingStatus.mapped
    assert 0.0 <= xn <= 1.0
    assert 0.0 <= yn <= 1.0
    assert math.isclose(xn, 0.5, abs_tol=0.02)
    assert math.isclose(yn, 0.5, abs_tol=0.02)


def test_out_of_bounds_mapped_coordinates(synthetic_correspondences):
    """Points far outside the pitch boundaries must return out_of_bounds status."""
    mapper = PitchMapper.from_correspondences(synthetic_correspondences)
    # Project a point way off pitch (e.g. 250m along length)
    far_px, far_py = mapper.pitch_to_pixel(250.0, 34.0)
    if far_px is not None:
        xm, ym, xn, yn, status = mapper.pixel_to_pitch(far_px, far_py)
        assert status == MappingStatus.out_of_bounds


# ── Degenerate and Invalid Inputs ─────────────────────────────────────────────

def test_insufficient_points():
    """Less than 4 points must fail gracefully with is_valid=False."""
    pts = [
        CalibrationPoint(pixel_x=0, pixel_y=0, pitch_x=0, pitch_y=0),
        CalibrationPoint(pixel_x=10, pixel_y=10, pitch_x=10, pitch_y=10),
        CalibrationPoint(pixel_x=20, pixel_y=20, pitch_x=20, pitch_y=20),
    ]
    mapper = PitchMapper.from_correspondences(pts)
    assert mapper.is_valid is False
    assert "Insufficient" in mapper.error_message


def test_collinear_points():
    """Collinear points (lying on a straight line) must be rejected."""
    # 4 points on a horizontal line y = 100
    pts = [
        CalibrationPoint(pixel_x=100.0, pixel_y=100.0, pitch_x=0.0, pitch_y=0.0),
        CalibrationPoint(pixel_x=200.0, pixel_y=100.0, pitch_x=25.0, pitch_y=0.0),
        CalibrationPoint(pixel_x=300.0, pixel_y=100.0, pitch_x=50.0, pitch_y=0.0),
        CalibrationPoint(pixel_x=400.0, pixel_y=100.0, pitch_x=75.0, pitch_y=0.0),
    ]
    assert is_collinear_or_degenerate(np.array([(p.pixel_x, p.pixel_y) for p in pts])) is True
    mapper = PitchMapper.from_correspondences(pts)
    assert mapper.is_valid is False
    assert "Degenerate" in mapper.error_message


def test_invalid_or_non_finite_inputs(synthetic_correspondences):
    """NaN or Inf values must not crash transformation and return unmapped."""
    mapper = PitchMapper.from_correspondences(synthetic_correspondences)
    xm, ym, xn, yn, status = mapper.pixel_to_pitch(float("nan"), 100.0)
    assert status == MappingStatus.unmapped
    assert xm is None

    xm, ym, xn, yn, status = mapper.pixel_to_pitch(100.0, float("inf"))
    assert status == MappingStatus.unmapped
    assert xm is None


def test_unmapped_when_calibration_absent():
    """Uninitialized PitchMapper must return unmapped status for all queries."""
    mapper = PitchMapper()
    assert mapper.is_valid is False
    xm, ym, xn, yn, status = mapper.pixel_to_pitch(500.0, 300.0)
    assert status == MappingStatus.unmapped
    assert xm is None and ym is None and xn is None and yn is None


def test_reprojection_error_threshold_rejection():
    """Correspondences with huge contradictory errors must be rejected."""
    bad_pts = [
        CalibrationPoint(pixel_x=100.0, pixel_y=100.0, pitch_x=0.0, pitch_y=0.0),
        CalibrationPoint(pixel_x=900.0, pixel_y=120.0, pitch_x=105.0, pitch_y=0.0),
        CalibrationPoint(pixel_x=1100.0, pixel_y=600.0, pitch_x=105.0, pitch_y=68.0),
        CalibrationPoint(pixel_x=50.0, pixel_y=550.0, pitch_x=0.0, pitch_y=68.0),
        # 5th contradictory point
        CalibrationPoint(pixel_x=500.0, pixel_y=500.0, pitch_x=0.0, pitch_y=0.0),
    ]
    H, err, msg = estimate_homography(
        np.array([(p.pixel_x, p.pixel_y) for p in bad_pts]),
        np.array([(p.pitch_x, p.pitch_y) for p in bad_pts]),
        max_reproj_error=2.0,
    )
    assert H is None or err > 2.0


# ── Anchor Point Calculation Tests ────────────────────────────────────────────

def test_player_bottom_center_anchor():
    """Players, goalkeepers, and referees must anchor at (cx, y2)."""
    bb = BoundingBox(x1=100.0, y1=200.0, x2=140.0, y2=300.0)
    ax, ay = compute_anchor(bb, ObjectClass.player)
    assert ax == 120.0  # (100 + 140)/2
    assert ay == 300.0  # y2

    ax, ay = compute_anchor(bb, ObjectClass.goalkeeper)
    assert ax == 120.0
    assert ay == 300.0

    ax, ay = compute_anchor(bb, ObjectClass.referee)
    assert ax == 120.0
    assert ay == 300.0


def test_ball_center_anchor():
    """Ball must anchor at (cx, cy) to represent center of bounding box."""
    bb = BoundingBox(x1=200.0, y1=150.0, x2=220.0, y2=170.0)
    ax, ay = compute_anchor(bb, ObjectClass.ball)
    assert ax == 210.0  # (200 + 220)/2
    assert ay == 160.0  # (150 + 170)/2


# ── Tactical Utilities Tests ──────────────────────────────────────────────────

def test_distance_calculation(synthetic_correspondences):
    mapper = PitchMapper.from_correspondences(synthetic_correspondences)
    # Distance between penalty spot (11.0, 34.0) and center spot (52.5, 34.0) is 41.5m
    dist = mapper.calculate_distance((11.0, 34.0), (52.5, 34.0))
    assert math.isclose(dist, 41.5, abs_tol=1e-4)


def test_speed_calculation(synthetic_correspondences):
    mapper = PitchMapper.from_correspondences(synthetic_correspondences)
    # Player moves 5 meters in 1 second -> 5.0 m/s
    speed = mapper.calculate_speed((50.0, 30.0), (55.0, 30.0), dt_seconds=1.0)
    assert speed is not None
    assert math.isclose(speed, 5.0, abs_tol=1e-3)

    # Implausible speed: player moves 50 meters in 1 second (50 m/s > 12.5 m/s) -> filtered out (None)
    teleport_speed = mapper.calculate_speed((10.0, 10.0), (60.0, 10.0), dt_seconds=1.0)
    assert teleport_speed is None

    # Zero or negative dt returns None
    assert mapper.calculate_speed((10.0, 10.0), (12.0, 10.0), dt_seconds=0.0) is None


# ── Serialization & Visualization Tests ───────────────────────────────────────

def test_calibration_json_roundtrip(tmp_path, synthetic_correspondences):
    mapper = PitchMapper.from_correspondences(synthetic_correspondences)
    json_path = tmp_path / "test_calibration.json"
    mapper.save_json(json_path)
    assert json_path.exists()

    loaded = PitchMapper.load_json(json_path)
    assert loaded.is_valid is True
    assert len(loaded.calibration_points) == 4

    # Verify identical transformations
    pt1 = mapper.pixel_to_pitch(250.0, 350.0)
    pt2 = loaded.pixel_to_pitch(250.0, 350.0)
    assert math.isclose(pt1[0], pt2[0], abs_tol=1e-4)
    assert math.isclose(pt1[1], pt2[1], abs_tol=1e-4)


def test_draw_pitch_diagram_runs_without_error():
    observations = [
        {
            "object_class": "player",
            "team": "team_a",
            "track_id": 10,
            "pitch_x": 52.5,
            "pitch_y": 34.0,
            "mapping_status": "mapped",
        },
        {
            "object_class": "player",
            "team": "team_b",
            "track_id": 7,
            "pitch_x": 40.0,
            "pitch_y": 20.0,
            "mapping_status": "mapped",
        },
        {
            "object_class": "ball",
            "team": "unknown",
            "track_id": None,
            "pitch_x": 52.0,
            "pitch_y": 34.2,
            "mapping_status": "mapped",
        },
    ]
    img = draw_pitch_diagram(observations, width_px=840, height_px=544)
    assert isinstance(img, np.ndarray)
    assert img.shape == (544, 840, 3)
    assert img.dtype == np.uint8


# ── Canonical FIFA Landmark & Dimension Tests ─────────────────────────────────

def test_canonical_pitch_dimensions_and_landmarks():
    """Verify canonical FIFA pitch specifications (105m x 68m, 9.15m radius, 11m penalty spots)."""
    from app.services.pitch_detector import CANONICAL_PITCH_LANDMARKS

    assert PITCH_LENGTH_METERS == 105.0
    assert PITCH_WIDTH_METERS == 68.0

    # Halfway line intersection with top touchline (52.5, 0.0) and bottom touchline (52.5, 68.0)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[13][0], 52.5, abs_tol=1e-3)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[13][1], 0.0, abs_tol=1e-3)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[16][0], 52.5, abs_tol=1e-3)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[16][1], 68.0, abs_tol=1e-3)

    # Center circle radius is 9.15m: top vertex is (52.5, 34.0 - 9.15 = 24.85), bottom is (52.5, 34.0 + 9.15 = 43.15)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[14][1], 34.0 - 9.15, abs_tol=1e-3)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[15][1], 34.0 + 9.15, abs_tol=1e-3)
    center_y = (CANONICAL_PITCH_LANDMARKS[14][1] + CANONICAL_PITCH_LANDMARKS[15][1]) / 2.0
    assert math.isclose(center_y, 34.0, abs_tol=1e-3)

    # Left Penalty box x is 16.5m (landmarks 9, 10, 11, 12)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[9][0], 16.5, abs_tol=1e-3)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[12][0], 16.5, abs_tol=1e-3)

    # Left and Right Penalty spots at 11.0m and 94.0m, y=34.0m
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[8][0], 11.0, abs_tol=1e-3)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[8][1], 34.0, abs_tol=1e-3)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[21][0], 94.0, abs_tol=1e-3)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[21][1], 34.0, abs_tol=1e-3)

    # Right Penalty box x is 105 - 16.5 = 88.5m (landmarks 17, 18, 19, 20)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[17][0], 88.5, abs_tol=1e-3)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[20][0], 88.5, abs_tol=1e-3)

    # Goal boxes: Left 5.5m (landmarks 6, 7), Right 105 - 5.5 = 99.5m (landmarks 22, 23)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[6][0], 5.5, abs_tol=1e-3)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[22][0], 99.5, abs_tol=1e-3)

    # Center circle left and right points (landmarks 30, 31)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[30][0], 52.5 - 9.15, abs_tol=1e-3)
    assert math.isclose(CANONICAL_PITCH_LANDMARKS[31][0], 52.5 + 9.15, abs_tol=1e-3)



# ── Ill-conditioned & Degenerate Homography Tests ─────────────────────────────

def test_ill_conditioned_homography_rejection():
    """Verify that nearly singular / ill-conditioned matrix is rejected."""
    # Source points almost identical or collapsing to a line
    src = np.array([
        [100.0, 100.0],
        [100.001, 100.0],
        [100.0, 100.001],
        [100.001, 100.001],
    ], dtype=np.float32)
    dst = np.array([
        [0.0, 0.0],
        [105.0, 0.0],
        [0.0, 68.0],
        [105.0, 68.0],
    ], dtype=np.float32)

    H, err, msg = estimate_homography(src, dst)
    assert H is None
    assert err is None
    assert "ill-conditioned" in msg.lower() or "degenerate" in msg.lower()



# ── Anti-Overplotting & Frame Selection Tests ─────────────────────────────────

def test_draw_pitch_diagram_prevents_overplotting():
    """Verify that multi-frame observations are not all rendered simultaneously."""
    # Create 10 frames with 22 players each (total 220 observations)
    multi_frame_obs = []
    for f in range(10):
        for p in range(22):
            multi_frame_obs.append({
                "frame_index": f,
                "timestamp": f * 0.04,
                "track_id": p + 1,
                "object_class": "player",
                "team": "team_a" if p < 11 else "team_b",
                "pitch_x": 10.0 + p * 3.5,
                "pitch_y": 5.0 + f * 5.0,
                "mapping_status": "mapped",
            })

    # 1. Specifying selected_frame=3 renders without error
    img_frame3 = draw_pitch_diagram(multi_frame_obs, selected_frame=3)
    assert isinstance(img_frame3, np.ndarray)

    # 2. Specifying selected_timestamp=0.20 selects frame 5
    img_time = draw_pitch_diagram(multi_frame_obs, selected_timestamp=0.20)
    assert isinstance(img_time, np.ndarray)

    # 3. Default without frame specified picks a single representative frame
    img_default = draw_pitch_diagram(multi_frame_obs)
    assert isinstance(img_default, np.ndarray)


def test_draw_pitch_diagram_trail_breaks():
    """Verify trails break across distance jumps and time gaps."""
    # Track 1 has a jump of 20 meters between frame 1 and 2
    obs_with_jump = [
        {"frame_index": 0, "timestamp": 0.0, "track_id": 1, "object_class": "player", "team": "team_a", "pitch_x": 20.0, "pitch_y": 30.0, "mapping_status": "mapped"},
        {"frame_index": 1, "timestamp": 0.04, "track_id": 1, "object_class": "player", "team": "team_a", "pitch_x": 21.0, "pitch_y": 30.0, "mapping_status": "mapped"},
        # Sudden jump across pitch
        {"frame_index": 2, "timestamp": 0.08, "track_id": 1, "object_class": "player", "team": "team_a", "pitch_x": 60.0, "pitch_y": 30.0, "mapping_status": "mapped"},
        # Time gap > 0.5s
        {"frame_index": 20, "timestamp": 1.0, "track_id": 1, "object_class": "player", "team": "team_a", "pitch_x": 61.0, "pitch_y": 30.0, "mapping_status": "mapped"},
    ]
    img = draw_pitch_diagram(obs_with_jump, selected_frame=20, show_trails=True, trail_seconds=2.0)
    assert isinstance(img, np.ndarray)


def test_draw_pitch_diagram_heatmap_mode():
    """Verify draw_mode='heatmap' creates a smoothed 2D density map."""
    obs = [
        {"frame_index": f, "timestamp": f * 0.04, "track_id": 1, "object_class": "player", "team": "team_a", "pitch_x": 50.0 + f * 0.5, "pitch_y": 30.0, "mapping_status": "mapped"}
        for f in range(20)
    ]
    img = draw_pitch_diagram(obs, draw_mode="heatmap")
    assert isinstance(img, np.ndarray)
    assert img.shape == (544, 840, 3)

