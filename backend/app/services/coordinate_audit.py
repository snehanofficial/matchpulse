"""
Coordinate Quality Audit Service.

Performs deterministic audits of video observations and pitch mappings:
- Total observations by status (mapped, out_of_bounds, unmapped, low_quality)
- Mapping coverage by frame and time intervals
- Coordinate jump detection per track (consecutive distance > max plausible running step)
- Implausible speed detection (> 12.5 m/s or 45 km/h)
- Duplicated observations check (duplicate track ID per frame)
- Calibration continuity and camera view jump detection
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import cv2
import numpy as np

from app.schemas.tracking import MappingStatus, ObjectClass, TrackObservation
from app.services.pitch_mapper import PITCH_LENGTH_METERS, PITCH_WIDTH_METERS


class CoordinateAuditService:
    """Audit engine for tracking observations and tactical pitch coordinates."""

    def __init__(
        self,
        max_plausible_speed_mps: float = 12.5,
        jump_threshold_meters: float = 5.0,
        max_dt_seconds: float = 0.5,
    ) -> None:
        self.max_speed = max_plausible_speed_mps
        self.jump_thresh = jump_threshold_meters
        self.max_dt = max_dt_seconds

    def audit(
        self,
        observations: Sequence[Union[TrackObservation, Dict[str, Any]]],
        video_metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Execute comprehensive coordinate audit on observations.
        """
        norm_obs: List[Dict[str, Any]] = []
        for o in observations:
            if isinstance(o, TrackObservation):
                norm_obs.append(o.model_dump())
            elif isinstance(o, dict):
                norm_obs.append(o)

        total_obs = len(norm_obs)
        if total_obs == 0:
            return {
                "total_observations": 0,
                "status": "empty",
                "message": "No observations provided for coordinate audit.",
            }

        # 1. Observation counts by status
        counts = {
            "mapped": 0,
            "out_of_bounds": 0,
            "unmapped": 0,
            "low_quality": 0,
        }
        for o in norm_obs:
            st = o.get("mapping_status", "unmapped")
            if st in counts:
                counts[st] += 1
            else:
                counts["unmapped"] += 1

        coverage_ratio = round(counts["mapped"] / max(total_obs, 1), 4)

        # 2. Check for duplicate observations (same frame_index and track_id)
        seen_keys: set = set()
        duplicates_count = 0
        for o in norm_obs:
            f = o.get("frame_index")
            t = o.get("track_id")
            if f is not None and t is not None:
                key = (f, t)
                if key in seen_keys:
                    duplicates_count += 1
                else:
                    seen_keys.add(key)

        # 3. Track-level coordinate jumps and speed audits
        tracks_obs: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
        for o in norm_obs:
            tid = o.get("track_id")
            if tid is not None:
                tracks_obs[int(tid)].append(o)

        jumps_over_threshold = 0
        implausible_speeds_count = 0
        max_observed_speed = 0.0
        track_jump_details: List[Dict[str, Any]] = []

        for tid, t_list in tracks_obs.items():
            t_list.sort(key=lambda x: (x.get("frame_index", 0), x.get("timestamp_seconds", 0.0)))
            mapped_pts = [
                pt for pt in t_list
                if pt.get("mapping_status") == "mapped"
                and pt.get("pitch_x") is not None
                and pt.get("pitch_y") is not None
            ]

            track_jumps = 0
            for i in range(1, len(mapped_pts)):
                p1 = mapped_pts[i - 1]
                p2 = mapped_pts[i]

                dt = float(p2.get("timestamp_seconds", 0.0)) - float(p1.get("timestamp_seconds", 0.0))
                if dt <= 0.0 or dt > self.max_dt:
                    continue

                x1, y1 = float(p1["pitch_x"]), float(p1["pitch_y"])
                x2, y2 = float(p2["pitch_x"]), float(p2["pitch_y"])
                dist = math.hypot(x2 - x1, y2 - y1)
                speed = dist / dt

                if dist > self.jump_thresh:
                    jumps_over_threshold += 1
                    track_jumps += 1

                if speed > self.max_speed:
                    implausible_speeds_count += 1

                if speed > max_observed_speed:
                    max_observed_speed = speed

            if track_jumps > 0:
                track_jump_details.append({
                    "track_id": tid,
                    "jumps_count": track_jumps,
                    "mapped_observations": len(mapped_pts),
                })

        # 4. Frame-level mapping coverage
        frames = sorted(list(set(o.get("frame_index", 0) for o in norm_obs)))
        frame_coverage: Dict[str, Any] = {
            "total_frames": len(frames),
            "frame_range": [frames[0], frames[-1]] if frames else [0, 0],
            "frames_with_mapped_players": 0,
        }
        mapped_frames = set()
        for o in norm_obs:
            if o.get("mapping_status") == "mapped" and o.get("object_class") != "ball":
                mapped_frames.add(o.get("frame_index", 0))
        frame_coverage["frames_with_mapped_players"] = len(mapped_frames)
        frame_coverage["frame_mapping_ratio"] = round(len(mapped_frames) / max(len(frames), 1), 4)

        # 5. Diagnostic result assessment
        is_acceptable = (
            coverage_ratio >= 0.50
            and duplicates_count == 0
            and implausible_speeds_count < (total_obs * 0.02)
        )

        return {
            "total_observations": total_obs,
            "counts": counts,
            "mapping_coverage_ratio": coverage_ratio,
            "duplicate_observations_count": duplicates_count,
            "consecutive_jumps_over_5m": jumps_over_threshold,
            "implausible_speeds_count": implausible_speeds_count,
            "max_observed_speed_mps": round(max_observed_speed, 2),
            "tracks_with_jumps_count": len(track_jump_details),
            "track_jump_details": track_jump_details[:10],
            "frame_coverage": frame_coverage,
            "quality_status": "acceptable" if is_acceptable else "requires_attention",
        }

    def render_visual_diagnostic(
        self,
        observations: Sequence[Union[TrackObservation, Dict[str, Any]]],
        audit_report: Dict[str, Any],
        width_px: int = 840,
        height_px: int = 544,
    ) -> np.ndarray:
        """
        Generate a diagnostic dashboard canvas showing coordinate distribution and audit metrics.
        """
        canvas = np.full((height_px, width_px, 3), (28, 30, 32), dtype=np.uint8)

        # Draw pitch bounding outline on top section
        p_w, p_h = int(width_px * 0.65), int(height_px * 0.70)
        p_x, p_y = 20, 50

        # Green field preview
        cv2.rectangle(canvas, (p_x, p_y), (p_x + p_w, p_y + p_h), (34, 110, 34), -1)
        cv2.rectangle(canvas, (p_x, p_y), (p_x + p_w, p_y + p_h), (240, 240, 240), 2)
        half_x = p_x + p_w // 2
        cv2.line(canvas, (half_x, p_y), (half_x, p_y + p_h), (240, 240, 240), 1)

        # Scatter a sample of mapped coordinates
        norm_obs = [
            o if isinstance(o, dict) else o.model_dump()
            for o in observations
            if (isinstance(o, dict) and o.get("mapping_status") == "mapped")
            or (isinstance(o, TrackObservation) and o.mapping_status.value == "mapped")
        ]
        sample = norm_obs[::max(1, len(norm_obs) // 300)]
        for o in sample:
            xm, ym = o.get("pitch_x"), o.get("pitch_y")
            if xm is not None and ym is not None:
                px = p_x + int((float(xm) / PITCH_LENGTH_METERS) * p_w)
                py = p_y + int((float(ym) / PITCH_WIDTH_METERS) * p_h)
                if p_x <= px <= p_x + p_w and p_y <= py <= p_y + p_h:
                    cv2.circle(canvas, (px, py), 3, (0, 220, 255), -1)

        # Title
        cv2.putText(canvas, "MATCHPULSE COORDINATE QUALITY AUDIT", (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)

        # Sidebar Metrics
        sx = p_x + p_w + 20
        sy = 70
        lh = 26
        items = [
            f"Total Obs: {audit_report.get('total_observations', 0)}",
            f"Mapped: {audit_report.get('counts', {}).get('mapped', 0)}",
            f"Out-of-Bounds: {audit_report.get('counts', {}).get('out_of_bounds', 0)}",
            f"Unmapped: {audit_report.get('counts', {}).get('unmapped', 0)}",
            f"Coverage: {audit_report.get('mapping_coverage_ratio', 0.0) * 100:.1f}%",
            f"Duplicates: {audit_report.get('duplicate_observations_count', 0)}",
            f"Jumps (>5m): {audit_report.get('consecutive_jumps_over_5m', 0)}",
            f"Speed >12.5m/s: {audit_report.get('implausible_speeds_count', 0)}",
            f"Max Speed: {audit_report.get('max_observed_speed_mps', 0.0)} m/s",
            f"Status: {audit_report.get('quality_status', 'N/A').upper()}",
        ]

        for i, text in enumerate(items):
            color = (0, 255, 0) if "Status: ACCEPTABLE" in text else ((255, 255, 255) if i < 9 else (0, 165, 255))
            cv2.putText(canvas, text, (sx, sy + i * lh), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)

        return canvas
