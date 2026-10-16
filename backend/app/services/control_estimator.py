"""
Control Estimator Service (Phase 4).

Estimates likely team control on a frame-by-frame basis using proximity heuristics,
ball visibility, pitch mapping evidence, and temporal smoothing with hysteresis.
"""
from __future__ import annotations

import logging
import math
from collections import defaultdict
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from app.schemas.events import ControlEstimate, EventDetectionConfig
from app.schemas.tracking import (
    MappingStatus,
    ObjectClass,
    TeamLabel,
    TrackObservation,
)

logger = logging.getLogger(__name__)


def compute_euclidean_distance(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    """Euclidean distance between two 2D points (meters or pixels)."""
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


class ControlEstimator:
    """
    Conservative, evidence-backed estimator of team ball control.

    Principles:
    1. Distance from ball to player is a heuristic, never proof of possession.
    2. Missing ball observations, contested balls, and unmapped states yield 'unknown'.
    3. Temporal smoothing with hysteresis prevents rapid artificial switching.
    """

    def __init__(self, config: Optional[EventDetectionConfig] = None) -> None:
        self.config = config or EventDetectionConfig()

    def estimate_frame_raw(
        self,
        frame_index: int,
        timestamp_seconds: float,
        ball_obs: Optional[Dict[str, Any]],
        player_obs: Sequence[Dict[str, Any]],
    ) -> ControlEstimate:
        """
        Compute instantaneous raw control estimate for a single frame.
        """
        # 1. No ball detected in this frame
        if ball_obs is None:
            return ControlEstimate(
                frame_index=frame_index,
                timestamp_seconds=timestamp_seconds,
                likely_team="unknown",
                ball_detected=False,
                ball_mapped=False,
                confidence=0.0,
                rule="ball_unobserved",
                is_ambiguous=False,
            )

        ball_is_mapped = (
            ball_obs.get("mapping_status") == MappingStatus.mapped.value
            and ball_obs.get("pitch_x") is not None
            and ball_obs.get("pitch_y") is not None
        )
        ball_px_anchor = (
            (ball_obs["bbox"]["x1"] + ball_obs["bbox"]["x2"]) / 2.0,
            (ball_obs["bbox"]["y1"] + ball_obs["bbox"]["y2"]) / 2.0,
        )

        # 2. No players detected
        if not player_obs:
            return ControlEstimate(
                frame_index=frame_index,
                timestamp_seconds=timestamp_seconds,
                likely_team="unknown",
                ball_detected=True,
                ball_mapped=ball_is_mapped,
                confidence=0.0,
                rule="no_players_observed",
                is_ambiguous=False,
            )

        # 3. Calculate distance from ball to each player
        player_distances: List[Tuple[float, Dict[str, Any], bool]] = []
        for p in player_obs:
            p_mapped = (
                ball_is_mapped
                and p.get("mapping_status") == MappingStatus.mapped.value
                and p.get("pitch_x") is not None
                and p.get("pitch_y") is not None
            )

            if p_mapped:
                dist_m = compute_euclidean_distance(
                    (float(ball_obs["pitch_x"]), float(ball_obs["pitch_y"])),
                    (float(p["pitch_x"]), float(p["pitch_y"])),
                )
                player_distances.append((dist_m, p, True))
            else:
                # Pixel distance fallback (using foot bottom-center for player)
                foot_anchor = (
                    (p["bbox"]["x1"] + p["bbox"]["x2"]) / 2.0,
                    float(p["bbox"]["y2"]),
                )
                dist_px = compute_euclidean_distance(ball_px_anchor, foot_anchor)
                player_distances.append((dist_px, p, False))

        player_distances.sort(key=lambda item: item[0])

        closest_dist, closest_player, is_metric = player_distances[0]
        closest_team = closest_player.get("team", TeamLabel.unknown.value)
        closest_track_id = closest_player.get("track_id")

        dist_m = closest_dist if is_metric else None
        dist_px = closest_dist if not is_metric else None

        # 4. Check maximum association distance (loose ball)
        max_dist = (
            self.config.max_ball_player_distance_meters
            if is_metric
            else self.config.max_ball_player_distance_pixels
        )
        if closest_dist > max_dist:
            return ControlEstimate(
                frame_index=frame_index,
                timestamp_seconds=timestamp_seconds,
                likely_team="unknown",
                nearest_player_track_id=closest_track_id,
                nearest_player_team=closest_team,
                distance_to_ball_meters=dist_m,
                distance_to_ball_pixels=dist_px,
                ball_detected=True,
                ball_mapped=ball_is_mapped,
                confidence=0.1,
                rule="distance_exceeded_loose_ball",
                is_ambiguous=False,
            )

        # 5. Check ambiguity between opposing teams
        is_ambiguous = False
        if len(player_distances) > 1:
            second_dist, second_player, _ = player_distances[1]
            second_team = second_player.get("team", TeamLabel.unknown.value)

            if closest_team != second_team and second_team != TeamLabel.unknown.value:
                margin = (
                    self.config.ambiguity_threshold_meters
                    if is_metric
                    else self.config.ambiguity_threshold_meters * 30.0
                )
                if (second_dist - closest_dist) < margin:
                    is_ambiguous = True

        if is_ambiguous:
            return ControlEstimate(
                frame_index=frame_index,
                timestamp_seconds=timestamp_seconds,
                likely_team="unknown",
                nearest_player_track_id=closest_track_id,
                nearest_player_team=closest_team,
                distance_to_ball_meters=dist_m,
                distance_to_ball_pixels=dist_px,
                ball_detected=True,
                ball_mapped=ball_is_mapped,
                confidence=0.2,
                rule="contested_proximity_ambiguous",
                is_ambiguous=True,
            )

        # 6. Check if closest player has unknown team
        if closest_team in (TeamLabel.unknown.value, "unknown", None):
            return ControlEstimate(
                frame_index=frame_index,
                timestamp_seconds=timestamp_seconds,
                likely_team="unknown",
                nearest_player_track_id=closest_track_id,
                nearest_player_team=closest_team,
                distance_to_ball_meters=dist_m,
                distance_to_ball_pixels=dist_px,
                ball_detected=True,
                ball_mapped=ball_is_mapped,
                confidence=0.25,
                rule="player_team_unclassified",
                is_ambiguous=False,
            )

        # 7. Candidate team control assigned
        base_conf = 0.65 if is_metric else 0.45
        # Proximity bonus
        if is_metric and closest_dist < 1.5:
            base_conf += 0.15
        elif not is_metric and closest_dist < 40.0:
            base_conf += 0.10

        rule_name = "player_proximity_mapped" if is_metric else "player_proximity_unmapped"

        return ControlEstimate(
            frame_index=frame_index,
            timestamp_seconds=timestamp_seconds,
            likely_team=closest_team,
            nearest_player_track_id=closest_track_id,
            nearest_player_team=closest_team,
            distance_to_ball_meters=dist_m,
            distance_to_ball_pixels=dist_px,
            ball_detected=True,
            ball_mapped=ball_is_mapped,
            confidence=round(min(base_conf, 0.85), 2),
            rule=rule_name,
            is_ambiguous=False,
        )

    def estimate_sequence(
        self,
        observations: Sequence[Union[TrackObservation, Dict[str, Any]]],
    ) -> List[ControlEstimate]:
        """
        Process an entire observation sequence into temporally smoothed,
        hysteresis-filtered control estimates.
        """
        obs_list: List[Dict[str, Any]] = []
        for o in observations:
            if isinstance(o, TrackObservation):
                obs_list.append(o.model_dump())
            elif isinstance(o, dict):
                obs_list.append(o)
            else:
                raise TypeError(f"Expected TrackObservation or dict, got {type(o)}")

        if not obs_list:
            return []

        # Group observations by frame index
        frames_dict: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
        frame_timestamps: Dict[int, float] = {}
        for o in obs_list:
            f_idx = int(o.get("frame_index", 0))
            frames_dict[f_idx].append(o)
            if f_idx not in frame_timestamps:
                frame_timestamps[f_idx] = float(o.get("timestamp_seconds", 0.0))

        sorted_frame_indices = sorted(frames_dict.keys())

        # Step 1: Compute raw instantaneous estimates
        raw_estimates: List[ControlEstimate] = []
        for f_idx in sorted_frame_indices:
            f_obs = frames_dict[f_idx]
            ts = frame_timestamps[f_idx]

            ball_item = next(
                (o for o in f_obs if o.get("object_class") == ObjectClass.ball.value),
                None,
            )
            player_items = [
                o for o in f_obs
                if o.get("object_class") in (
                    ObjectClass.player.value,
                    ObjectClass.goalkeeper.value,
                )
            ]

            est = self.estimate_frame_raw(f_idx, ts, ball_item, player_items)
            raw_estimates.append(est)

        # Step 2: Temporal smoothing with hysteresis
        smoothed_estimates: List[ControlEstimate] = self._apply_temporal_smoothing(raw_estimates)
        return smoothed_estimates

    def _apply_temporal_smoothing(
        self,
        raw_estimates: List[ControlEstimate],
    ) -> List[ControlEstimate]:
        """
        Apply temporal smoothing and hysteresis to prevent rapid switching.

        Rules:
        - A new team must maintain control continuously for >= min_control_duration_seconds
          before an active state switch is accepted.
        - Momentary dropouts (1 or 2 frames of missing ball <= 0.15s) retain prior control
          if the same team re-emerges immediately.
        - Contested or opposing-team observations immediately break continuity.
        """
        if not raw_estimates:
            return []

        smoothed: List[ControlEstimate] = []
        active_team: str = "unknown"
        candidate_team: str = "unknown"
        candidate_start_ts: float = 0.0

        min_duration = self.config.min_control_duration_seconds

        for i, curr in enumerate(raw_estimates):
            raw_team = curr.likely_team
            ts = curr.timestamp_seconds

            # Handle momentary single-frame dropout (e.g. ball flicker <= 0.15s)
            if raw_team == "unknown" and active_team != "unknown":
                # Look ahead to see if the same team resumes within 0.15 seconds
                resumes_same = False
                for j in range(i + 1, min(i + 4, len(raw_estimates))):
                    dt_ahead = raw_estimates[j].timestamp_seconds - ts
                    if dt_ahead > 0.15:
                        break
                    if raw_estimates[j].likely_team == active_team:
                        resumes_same = True
                        break

                if resumes_same:
                    # Bridge the brief flicker with lower confidence
                    smoothed.append(
                        curr.model_copy(
                            update={
                                "likely_team": active_team,
                                "confidence": round(curr.confidence * 0.7, 2),
                                "rule": f"{curr.rule}_smoothed_held",
                            }
                        )
                    )
                    continue

            # State transition hysteresis
            if raw_team != active_team:
                if raw_team != candidate_team:
                    # Start tracking candidate change
                    candidate_team = raw_team
                    candidate_start_ts = ts
                else:
                    # Continue tracking candidate change
                    elapsed = ts - candidate_start_ts
                    if elapsed >= min_duration:
                        # Hysteresis threshold satisfied: commit new active team
                        active_team = candidate_team
            else:
                # Same as active team: reset candidate
                candidate_team = active_team
                candidate_start_ts = ts

            # Emit estimate reflecting smoothed active team
            if active_team == raw_team and active_team != "unknown":
                smoothed.append(curr)
            elif active_team != "unknown" and raw_team != active_team:
                # In transition window: emit with transition indicator
                smoothed.append(
                    curr.model_copy(
                        update={
                            "likely_team": "unknown" if candidate_team != active_team else active_team,
                            "rule": f"{curr.rule}_hysteresis_transition",
                            "confidence": round(min(curr.confidence, 0.4), 2),
                        }
                    )
                )
            else:
                smoothed.append(curr)

        return smoothed
