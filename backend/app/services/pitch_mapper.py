"""
Pitch mapping and normalized tactical coordinates subsystem.

Canonical Pitch Coordinate System:
----------------------------------
- Origin (0.0, 0.0): Top-left corner of the football pitch (when viewing pitch horizontally).
- X-axis: Along pitch length, from 0.0m to 105.0m.
- Y-axis: Across pitch width, from 0.0m to 68.0m.
- Normalized X: x_normalized = x_meters / 105.0 in [0.0, 1.0].
- Normalized Y: y_normalized = y_meters / 68.0 in [0.0, 1.0].
- Units: Meters for pitch_x, pitch_y; dimensionless [0.0..1.0] for normalized; pixels for anchor.
"""
from __future__ import annotations

from collections import defaultdict
import json
import logging
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import cv2
import numpy as np

from app.schemas.tracking import (
    BoundingBox,
    CalibrationPoint,
    MappingStatus,
    ObjectClass,
    PitchCalibration,
    TrackObservation,
)


logger = logging.getLogger(__name__)

# Canonical FIFA pitch dimensions in meters
PITCH_LENGTH_METERS: float = 105.0
PITCH_WIDTH_METERS: float = 68.0

# Pitch boundaries tolerance margin (meters outside touchline for players near sidelines/benches)
PITCH_MARGIN_METERS: float = 6.0

# Human athletic limits: maximum plausible running speed in football (~12.0 m/s or 43 km/h)
MAX_PLAUSIBLE_SPEED_MPS: float = 12.5


def compute_anchor(bbox: BoundingBox, object_class: ObjectClass) -> Tuple[float, float]:
    """
    Calculate the 2D pixel anchor point for ground projection.

    - Players, Goalkeepers, Referees: Bottom-center of the bounding box ((x1 + x2)/2, y2).
      This approximates the ground contact point of the player's feet.
    - Ball: Bounding box center ((x1 + x2)/2, (y1 + y2)/2).
      Note: When the ball is airborne, the center does not correspond to the ground plane.
    """
    cx = (bbox.x1 + bbox.x2) / 2.0
    if object_class in (ObjectClass.player, ObjectClass.goalkeeper, ObjectClass.referee):
        return (cx, float(bbox.y2))
    # Ball or unknown
    cy = (bbox.y1 + bbox.y2) / 2.0
    return (cx, cy)


def is_collinear_or_degenerate(points: np.ndarray, eps: float = 1e-4) -> bool:
    """
    Check if a set of 2D points is degenerate or collinear (cannot span a 2D plane).
    """
    if len(points) < 3:
        return True
    # Check bounding box size
    ranges = np.ptp(points, axis=0)
    if ranges[0] < eps or ranges[1] < eps:
        return True
    # Singular value decomposition on centered points
    centered = points - np.mean(points, axis=0)
    _, s, _ = np.linalg.svd(centered)
    if len(s) < 2 or s[1] < eps:
        return True
    return False


def estimate_homography(
    src_pixels: np.ndarray,
    dst_pitch: np.ndarray,
    max_reproj_error: float = 8.0,
) -> Tuple[Optional[np.ndarray], Optional[float], Optional[str]]:
    """
    Estimate and validate a 3x3 homography matrix from pixel points to pitch meters.

    Returns:
        (H, mean_reprojection_error_meters, error_message)
    """
    src = np.asarray(src_pixels, dtype=np.float64)
    dst = np.asarray(dst_pitch, dtype=np.float64)

    if len(src) < 4 or len(dst) < 4:
        return None, None, f"Insufficient points: {len(src)} provided, at least 4 required."

    if len(src) != len(dst):
        return None, None, f"Mismatched points: {len(src)} source vs {len(dst)} destination."

    # Validate finite values
    if not np.all(np.isfinite(src)) or not np.all(np.isfinite(dst)):
        return None, None, "Invalid input: non-finite or NaN values detected in correspondences."

    # Check for degenerate/collinear source or destination points
    if is_collinear_or_degenerate(src):
        return None, None, "Degenerate source points: points are collinear or span zero area."
    if is_collinear_or_degenerate(dst):
        return None, None, "Degenerate destination points: points are collinear or span zero area."

    # Compute homography (use RANSAC if > 4 points, exact if exactly 4)
    method = cv2.RANSAC if len(src) > 4 else 0
    H, mask = cv2.findHomography(src, dst, method, ransacReprojThreshold=3.0)

    if H is None or H.shape != (3, 3):
        return None, None, "OpenCV failed to solve for a valid 3x3 homography matrix."

    # Check RANSAC inlier count when estimating with > 4 points
    if mask is not None:
        inliers_count = int(np.sum(mask))
        if inliers_count < 4:
            return None, None, f"Insufficient inliers: only {inliers_count} inliers found by RANSAC."

    # Numerical validity: check determinant and condition number
    det = np.linalg.det(H)
    if abs(det) < 1e-12 or np.isnan(det):
        return None, None, f"Singular homography matrix (det={det})."

    cond = np.linalg.cond(H)
    if cond > 1e8 or np.isnan(cond):
        return None, None, f"Ill-conditioned homography matrix (cond={cond:.2e})."

    # Orient H such that correspondences have positive homogeneous divisor w
    src_h = np.column_stack([src, np.ones(len(src))])
    proj_h = (H @ src_h.T).T
    w = proj_h[:, 2:]
    if np.mean(w) < 0:
        H = -H
        proj_h = -proj_h
        w = -w

    # Check for zero or negative homogeneous divisor (behind camera)
    if np.any(np.abs(w) < 1e-6):
        return None, None, "Projection produces points at infinity (divisor near zero)."

    proj_xy = proj_h[:, :2] / w
    errors = np.linalg.norm(proj_xy - dst, axis=1)
    overall_error = float(np.mean(errors))

    # If mask is available, check inlier consensus and compute mean error on inliers
    if mask is not None and np.sum(mask) >= 4:
        inlier_mask = mask.ravel() == 1
        inlier_ratio = float(np.mean(inlier_mask))
        if inlier_ratio < 0.85:
            return None, overall_error, f"Poor landmark consensus: inlier ratio {inlier_ratio:.1%} is below 85%."
        mean_error = float(np.mean(errors[inlier_mask]))
    else:
        mean_error = overall_error

    if mean_error > max_reproj_error:
        return None, mean_error, f"Reprojection error ({mean_error:.2f}m) exceeds threshold ({max_reproj_error}m)."

    return H, mean_error, None



class PitchMapper:
    """
    Transforms coordinates between video pixel space and canonical pitch space (105m x 68m).
    """

    def __init__(
        self,
        homography_matrix: Optional[Union[np.ndarray, List[List[float]]]] = None,
        pitch_length: float = PITCH_LENGTH_METERS,
        pitch_width: float = PITCH_WIDTH_METERS,
        margin: float = PITCH_MARGIN_METERS,
        reprojection_error: Optional[float] = None,
        calibration_points: Optional[List[CalibrationPoint]] = None,
    ) -> None:
        self.pitch_length = pitch_length
        self.pitch_width = pitch_width
        self.margin = margin
        self.reprojection_error = reprojection_error
        self.calibration_points = calibration_points or []

        self.H: Optional[np.ndarray] = None
        self.H_inv: Optional[np.ndarray] = None
        self.is_valid: bool = False
        self.error_message: Optional[str] = None

        if homography_matrix is not None:
            self._set_homography(np.asarray(homography_matrix, dtype=np.float64))

    def _set_homography(self, H: np.ndarray) -> None:
        if H.shape != (3, 3) or not np.all(np.isfinite(H)):
            self.is_valid = False
            self.error_message = "Invalid homography matrix shape or non-finite elements."
            return

        det = np.linalg.det(H)
        if abs(det) < 1e-12:
            self.is_valid = False
            self.error_message = f"Singular homography matrix (det={det})."
            return

        try:
            H_cand = H.copy()
            if self.calibration_points:
                w_vals = [
                    H_cand[2, 0] * cp.pixel_x + H_cand[2, 1] * cp.pixel_y + H_cand[2, 2]
                    for cp in self.calibration_points
                ]
                if np.mean(w_vals) < 0:
                    H_cand = -H_cand

            scale = abs(H_cand[2, 2]) if abs(H_cand[2, 2]) > 1e-12 else 1.0
            self.H = H_cand / scale
            self.H_inv = np.linalg.inv(self.H)
            self.is_valid = True
            self.error_message = None
        except np.linalg.LinAlgError as e:
            self.is_valid = False
            self.error_message = f"Matrix inversion failed: {e}"

    @classmethod
    def from_correspondences(
        cls,
        correspondences: Sequence[Union[CalibrationPoint, Dict[str, Any]]],
        max_reproj_error: float = 8.0,
    ) -> PitchMapper:
        """
        Create a PitchMapper by estimating a homography from pixel-to-pitch correspondences.
        """
        parsed_pts: List[CalibrationPoint] = []
        src_list: List[Tuple[float, float]] = []
        dst_list: List[Tuple[float, float]] = []

        for pt in correspondences:
            if isinstance(pt, dict):
                cp = CalibrationPoint(**pt)
            elif isinstance(pt, CalibrationPoint):
                cp = pt
            else:
                raise TypeError(f"Expected CalibrationPoint or dict, got {type(pt)}")
            parsed_pts.append(cp)
            src_list.append((cp.pixel_x, cp.pixel_y))
            dst_list.append((cp.pitch_x, cp.pitch_y))

        mapper = cls(calibration_points=parsed_pts)
        H, mean_err, err_msg = estimate_homography(
            np.array(src_list),
            np.array(dst_list),
            max_reproj_error=max_reproj_error,
        )

        if H is not None:
            mapper._set_homography(H)
            mapper.reprojection_error = mean_err
        else:
            mapper.is_valid = False
            mapper.error_message = err_msg

        return mapper

    def pixel_to_pitch(
        self,
        pixel_x: float,
        pixel_y: float,
    ) -> Tuple[Optional[float], Optional[float], Optional[float], Optional[float], MappingStatus]:
        """
        Transform a pixel point (px, py) to real-world pitch meters and normalized coordinates.

        Returns:
            (pitch_x_m, pitch_y_m, x_norm, y_norm, mapping_status)
        """
        if not self.is_valid or self.H is None:
            return None, None, None, None, MappingStatus.unmapped

        if pixel_x is None or pixel_y is None:
            return None, None, None, None, MappingStatus.unmapped

        if not math.isfinite(pixel_x) or not math.isfinite(pixel_y):
            return None, None, None, None, MappingStatus.unmapped

        pt_h = np.array([pixel_x, pixel_y, 1.0], dtype=np.float64)
        proj = self.H @ pt_h
        w = proj[2]

        # Points with w <= 0 or near zero lie behind or at the camera projection plane
        if abs(w) < 1e-6 or w < 0:
            return None, None, None, None, MappingStatus.unmapped

        x_m = float(proj[0] / w)
        y_m = float(proj[1] / w)

        x_norm = float(x_m / self.pitch_length)
        y_norm = float(y_m / self.pitch_width)

        # Check bounds: allow a small margin around touchlines for out-of-bounds players
        min_x = -self.margin
        max_x = self.pitch_length + self.margin
        min_y = -self.margin
        max_y = self.pitch_width + self.margin

        if (min_x <= x_m <= max_x) and (min_y <= y_m <= max_y):
            return x_m, y_m, x_norm, y_norm, MappingStatus.mapped
        else:
            return x_m, y_m, x_norm, y_norm, MappingStatus.out_of_bounds

    def pitch_to_pixel(
        self,
        pitch_x: float,
        pitch_y: float,
    ) -> Tuple[Optional[float], Optional[float]]:
        """
        Transform canonical pitch coordinates (meters) back to image pixel space.

        Returns:
            (pixel_x, pixel_y) or (None, None) if transformation fails.
        """
        if not self.is_valid or self.H_inv is None:
            return None, None

        if not math.isfinite(pitch_x) or not math.isfinite(pitch_y):
            return None, None

        pt_h = np.array([pitch_x, pitch_y, 1.0], dtype=np.float64)
        proj = self.H_inv @ pt_h
        w = proj[2]

        if abs(w) < 1e-6 or w < 0:
            return None, None

        return float(proj[0] / w), float(proj[1] / w)

    def calculate_distance(
        self,
        p1: Tuple[float, float],
        p2: Tuple[float, float],
    ) -> float:
        """
        Calculate Euclidean distance between two points in pitch meters.
        """
        return math.hypot(p2[0] - p1[0], p2[1] - p1[1])

    def calculate_speed(
        self,
        p1: Tuple[float, float],
        p2: Tuple[float, float],
        dt_seconds: float,
    ) -> Optional[float]:
        """
        Calculate speed in m/s between two pitch observations.
        Returns None if dt <= 0 or speed exceeds human athletic plausibility (teleportation/ID switch).
        """
        if dt_seconds <= 1e-4:
            return None
        dist = self.calculate_distance(p1, p2)
        speed = dist / dt_seconds
        if speed > MAX_PLAUSIBLE_SPEED_MPS:
            logger.debug("Implausible speed %.2f m/s filtered (teleportation/track ID jump).", speed)
            return None
        return speed

    def to_calibration_schema(self) -> PitchCalibration:
        """Export as Pydantic PitchCalibration schema."""
        h_list = self.H.tolist() if self.H is not None else None
        return PitchCalibration(
            points=self.calibration_points,
            reprojection_error_meters=self.reprojection_error,
            homography_matrix=h_list,
            is_valid=self.is_valid,
            error_message=self.error_message,
            pitch_length_meters=self.pitch_length,
            pitch_width_meters=self.pitch_width,
        )

    def save_json(self, path: Union[str, Path]) -> None:
        """Save calibration data to a JSON file."""
        data = self.to_calibration_schema().model_dump()
        Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")

    @classmethod
    def load_json(cls, path: Union[str, Path]) -> PitchMapper:
        """Load calibration from a JSON file."""
        content = Path(path).read_text(encoding="utf-8")
        data = json.loads(content)
        if "homography_matrix" in data and data["homography_matrix"] is not None:
            points = [CalibrationPoint(**p) for p in data.get("points", [])]
            mapper = cls(
                homography_matrix=data["homography_matrix"],
                pitch_length=data.get("pitch_length_meters", PITCH_LENGTH_METERS),
                pitch_width=data.get("pitch_width_meters", PITCH_WIDTH_METERS),
                reprojection_error=data.get("reprojection_error_meters"),
                calibration_points=points,
            )
            return mapper
        elif "points" in data and len(data["points"]) >= 4:
            return cls.from_correspondences(data["points"])
        else:
            mapper = cls()
            mapper.is_valid = False
            mapper.error_message = "Invalid JSON: missing homography matrix and insufficient points."
            return mapper


def draw_pitch_diagram(
    observations: Sequence[Union[TrackObservation, Dict[str, Any]]],
    width_px: int = 840,
    height_px: int = 544,
    show_labels: bool = True,
    selected_frame: Optional[int] = None,
    selected_timestamp: Optional[float] = None,
    show_trails: bool = False,
    trail_seconds: float = 2.0,
    draw_mode: str = "current",  # "current", "trails", "heatmap"
) -> np.ndarray:
    """
    Render a 2D top-down pitch diagram showing mapped player anchors and ball.
    Scale: width_px / 105.0 meters horizontally, height_px / 68.0 meters vertically.

    Temporal Consistency & Interpretability Rules:
    - If multiple frames are present, plots only the single selected frame
      (or the frame with maximum mapped players if none specified).
    - Never overplots all historical video observations simultaneously.
    - Historical trails are an optional separate layer, breaking across missing
      observations, large distance jumps (> 8m), and never bridging different track IDs.
    - Full-match historical movement can be rendered cleanly via draw_mode="heatmap".
    """
    canvas = np.full((height_px, width_px, 3), (34, 110, 34), dtype=np.uint8)

    sx = width_px / PITCH_LENGTH_METERS
    sy = height_px / PITCH_WIDTH_METERS

    def to_canvas(xm: float, ym: float) -> Tuple[int, int]:
        return int(round(xm * sx)), int(round(ym * sy))

    white = (240, 240, 240)
    line_th = 2

    # Outer boundary
    cv2.rectangle(canvas, (0, 0), (width_px - 1, height_px - 1), white, line_th)

    # Halfway line
    half_x, _ = to_canvas(PITCH_LENGTH_METERS / 2.0, 0.0)
    cv2.line(canvas, (half_x, 0), (half_x, height_px - 1), white, line_th)

    # Center circle (radius 9.15m) and center spot
    cx, cy = to_canvas(PITCH_LENGTH_METERS / 2.0, PITCH_WIDTH_METERS / 2.0)
    rx = int(round(9.15 * sx))
    ry = int(round(9.15 * sy))
    cv2.ellipse(canvas, (cx, cy), (rx, ry), 0, 0, 360, white, line_th)
    cv2.circle(canvas, (cx, cy), 4, white, -1)

    # Penalty areas (16.5m deep, 40.32m wide)
    pw_top = (PITCH_WIDTH_METERS - 40.32) / 2.0
    pw_bot = (PITCH_WIDTH_METERS + 40.32) / 2.0
    p1 = to_canvas(0.0, pw_top)
    p2 = to_canvas(16.5, pw_bot)
    cv2.rectangle(canvas, p1, p2, white, line_th)

    # Left penalty spot (11.0m from goal line, center of width)
    l_spot = to_canvas(11.0, PITCH_WIDTH_METERS / 2.0)
    cv2.circle(canvas, l_spot, 3, white, -1)

    # Right penalty area
    p3 = to_canvas(PITCH_LENGTH_METERS - 16.5, pw_top)
    p4 = to_canvas(PITCH_LENGTH_METERS, pw_bot)
    cv2.rectangle(canvas, p3, p4, white, line_th)

    # Right penalty spot
    r_spot = to_canvas(PITCH_LENGTH_METERS - 11.0, PITCH_WIDTH_METERS / 2.0)
    cv2.circle(canvas, r_spot, 3, white, -1)

    # Goal areas (5.5m deep, 18.32m wide)
    gw_top = (PITCH_WIDTH_METERS - 18.32) / 2.0
    gw_bot = (PITCH_WIDTH_METERS + 18.32) / 2.0
    cv2.rectangle(canvas, to_canvas(0.0, gw_top), to_canvas(5.5, gw_bot), white, line_th)
    cv2.rectangle(
        canvas,
        to_canvas(PITCH_LENGTH_METERS - 5.5, gw_top),
        to_canvas(PITCH_LENGTH_METERS, gw_bot),
        white,
        line_th,
    )

    if not observations:
        cv2.putText(
            canvas,
            "No Tracking Observations Available",
            (width_px // 2 - 160, height_px // 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (180, 180, 180),
            1,
            cv2.LINE_AA,
        )
        return canvas

    # Normalize observations to dicts
    norm_obs: List[Dict[str, Any]] = []
    for obs in observations:
        if isinstance(obs, TrackObservation):
            norm_obs.append(obs.model_dump())
        elif isinstance(obs, dict):
            norm_obs.append(obs)

    # Check distinct frames
    frame_indices = sorted(list(set(o.get("frame_index", 0) for o in norm_obs)))
    all_timestamps = {o.get("frame_index", 0): o.get("timestamp_seconds", 0.0) for o in norm_obs}

    # Determine target frame
    if selected_frame is not None:
        target_frame = selected_frame
    elif selected_timestamp is not None:
        # Find frame closest to timestamp
        target_frame = min(
            frame_indices,
            key=lambda f: abs(all_timestamps.get(f, 0.0) - selected_timestamp),
        )
    elif len(frame_indices) > 1:
        # Multi-frame observation dataset: pick representative frame with most mapped players
        mapped_by_frame: Dict[int, int] = defaultdict(int)
        for o in norm_obs:
            if o.get("mapping_status") == "mapped" and o.get("object_class") != "ball":
                mapped_by_frame[o.get("frame_index", 0)] += 1
        if mapped_by_frame:
            mid = frame_indices[len(frame_indices) // 2]
            target_frame = max(
                mapped_by_frame.keys(),
                key=lambda f: (mapped_by_frame[f], -abs(f - mid)),
            )
        else:
            target_frame = frame_indices[0]
    else:
        target_frame = frame_indices[0]

    target_ts = all_timestamps.get(target_frame, 0.0)

    # ── Heatmap Mode ──────────────────────────────────────────────────────────
    if draw_mode == "heatmap":
        heat_grid = np.zeros((height_px, width_px), dtype=np.float32)
        for o in norm_obs:
            if o.get("mapping_status") == "mapped" and o.get("object_class") != "ball":
                xm, ym = o.get("pitch_x"), o.get("pitch_y")
                if xm is not None and ym is not None:
                    px, py = to_canvas(float(xm), float(ym))
                    if 0 <= px < width_px and 0 <= py < height_px:
                        heat_grid[py, px] += 1.0

        if np.max(heat_grid) > 0:
            heat_blur = cv2.GaussianBlur(heat_grid, (31, 31), 0)
            heat_norm = cv2.normalize(heat_blur, None, 0, 255, cv2.NORM_MINMAX, dtype=cv2.CV_8U)
            heat_color = cv2.applyColorMap(heat_norm, cv2.COLORMAP_JET)
            # Blend onto pitch canvas where heat > 15
            mask = heat_norm > 15
            canvas[mask] = cv2.addWeighted(canvas, 0.45, heat_color, 0.55, 0)[mask]

            cv2.putText(
                canvas,
                f"Full-Match Player Density Heatmap ({len(norm_obs)} obs)",
                (14, 26),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (240, 240, 240),
                1,
                cv2.LINE_AA,
            )
            return canvas

    # Colors for teams (BGR)
    color_map = {
        "team_a": (255, 20, 147),     # Deep Pink
        "team_b": (0, 191, 255),      # Deep Sky Blue
        "referee": (0, 165, 255),     # Orange
        "unknown": (180, 180, 180),   # Grey
    }

    # ── Historical Trails Layer (Optional, max trail_seconds) ──────────────────
    if show_trails or draw_mode == "trails":
        trail_min_ts = max(0.0, target_ts - trail_seconds)
        # Group historical observations by track_id
        tracks_hist: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
        for o in norm_obs:
            tid = o.get("track_id")
            ts = o.get("timestamp_seconds", 0.0)
            if tid is not None and trail_min_ts <= ts <= target_ts:
                if o.get("mapping_status") == "mapped":
                    tracks_hist[int(tid)].append(o)

        overlay = canvas.copy()
        for tid, points in tracks_hist.items():
            if len(points) < 2:
                continue
            points.sort(key=lambda x: x.get("timestamp_seconds", 0.0))
            team = points[-1].get("team", "unknown")
            color = color_map.get(team, color_map["unknown"])

            for i in range(1, len(points)):
                p_prev, p_curr = points[i - 1], points[i]
                dt = p_curr.get("timestamp_seconds", 0.0) - p_prev.get("timestamp_seconds", 0.0)
                # Break trail across large time gaps (> 0.5s)
                if dt <= 0.0 or dt > 0.5:
                    continue

                x1, y1 = float(p_prev["pitch_x"]), float(p_prev["pitch_y"])
                x2, y2 = float(p_curr["pitch_x"]), float(p_curr["pitch_y"])

                # Break trail across impossible coordinate jumps (> 8.0 m)
                if math.hypot(x2 - x1, y2 - y1) > 8.0:
                    continue

                pt1 = to_canvas(x1, y1)
                pt2 = to_canvas(x2, y2)
                if 0 <= pt1[0] < width_px and 0 <= pt1[1] < height_px and 0 <= pt2[0] < width_px and 0 <= pt2[1] < height_px:
                    alpha = (i / len(points))
                    thickness = max(1, int(round(1.5 * alpha)))
                    cv2.line(overlay, pt1, pt2, color, thickness, cv2.LINE_AA)

        canvas = cv2.addWeighted(overlay, 0.7, canvas, 0.3, 0)

    # ── Current Positions at target_frame ─────────────────────────────────────
    frame_obs = [o for o in norm_obs if o.get("frame_index") == target_frame]
    # Deduplicate: at most ONE observation per track ID
    seen_tracks: set = set()
    deduped_frame_obs: List[Dict[str, Any]] = []
    ball_candidate: Optional[Dict[str, Any]] = None

    for obs in frame_obs:
        obj_cls = obs.get("object_class", "player")
        tid = obs.get("track_id")
        if obj_cls == "ball":
            if ball_candidate is None or obs.get("confidence", 0.0) > ball_candidate.get("confidence", 0.0):
                ball_candidate = obs
        elif tid is not None:
            if tid not in seen_tracks:
                seen_tracks.add(tid)
                deduped_frame_obs.append(obs)
        else:
            deduped_frame_obs.append(obs)

    if ball_candidate is not None:
        deduped_frame_obs.append(ball_candidate)

    # Plot markers
    for obs in deduped_frame_obs:
        status = obs.get("mapping_status", "unmapped")
        xm = obs.get("pitch_x")
        ym = obs.get("pitch_y")
        obj_cls = obs.get("object_class", "player")
        team = obs.get("team", "unknown")
        tid = obs.get("track_id")

        if status != "mapped" or xm is None or ym is None:
            continue

        px, py = to_canvas(float(xm), float(ym))
        if not (0 <= px < width_px and 0 <= py < height_px):
            continue

        if obj_cls == "ball":
            # Bright neon green circle for ball
            cv2.circle(canvas, (px, py), 6, (57, 255, 20), -1)
            cv2.circle(canvas, (px, py), 7, (0, 0, 0), 1)
        else:
            color = color_map.get(team, color_map["unknown"])
            if obj_cls == "referee":
                color = color_map["referee"]
            cv2.circle(canvas, (px, py), 7, color, -1)
            cv2.circle(canvas, (px, py), 8, (20, 20, 20), 1)

            if show_labels and tid is not None:
                lbl = str(tid)
                cv2.putText(
                    canvas,
                    lbl,
                    (px - 4, py - 9),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.35,
                    (255, 255, 255),
                    1,
                    cv2.LINE_AA,
                )

    # Tactical info badge
    time_str = f"t = {target_ts:.2f}s  (Frame {target_frame})"
    cv2.putText(
        canvas,
        time_str,
        (width_px - 170, height_px - 12),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.38,
        (220, 220, 220),
        1,
        cv2.LINE_AA,
    )

    return canvas

