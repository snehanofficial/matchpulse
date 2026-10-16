"""
Spatial Analytics Service (Phase 3).

Computes deterministic tactical metrics:
- Player displacement between valid observations
- Approximate speed using timestamps and sampling intervals
- Forward progression relative to explicitly configured attacking direction
- Pitch-third classification (defensive, middle, attacking)
- Player position summaries by team
- Ball movement only when coordinate and detection evidence supports it
- Robust rejection of discontinuities, missing data, and invalid mappings
"""
from __future__ import annotations

import logging
import math
from collections import defaultdict
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from app.schemas.spatial import (
    AttackingDirection,
    BallSpatialSummary,
    MappingQualitySummary,
    MatchContextConfig,
    PitchThird,
    PlayerSpatialSummary,
    SpatialAnalyticsResult,
    TeamSpatialSummary,
    ThirdDistribution,
)
from app.schemas.tracking import (
    MappingStatus,
    ObjectClass,
    TeamLabel,
    TrackObservation,
)

logger = logging.getLogger(__name__)


def classify_pitch_third(
    pitch_x: Optional[float],
    direction: AttackingDirection,
    defensive_boundary: float = 35.0,
    attacking_boundary: float = 70.0,
    pitch_length: float = 105.0,
) -> PitchThird:
    """
    Classify a player's canonical pitch X coordinate into defensive, middle, or attacking third
    relative to their team's configured attacking direction.

    - left_to_right:
        [0.0, defensive_boundary) -> defensive
        [defensive_boundary, attacking_boundary] -> middle
        (attacking_boundary, pitch_length] -> attacking
    - right_to_left:
        (attacking_boundary, pitch_length] -> defensive (defending goal at x=105m)
        [defensive_boundary, attacking_boundary] -> middle
        [0.0, defensive_boundary) -> attacking (attacking goal at x=0m)
    - unknown:
        Returns PitchThird.unknown (direction cannot be inferred).
    """
    if pitch_x is None or not math.isfinite(pitch_x):
        return PitchThird.unknown

    if direction == AttackingDirection.unknown:
        return PitchThird.unknown

    if direction == AttackingDirection.left_to_right:
        if pitch_x < defensive_boundary:
            return PitchThird.defensive
        elif pitch_x > attacking_boundary:
            return PitchThird.attacking
        else:
            return PitchThird.middle

    elif direction == AttackingDirection.right_to_left:
        if pitch_x > attacking_boundary:
            return PitchThird.defensive
        elif pitch_x < defensive_boundary:
            return PitchThird.attacking
        else:
            return PitchThird.middle

    return PitchThird.unknown


def compute_displacement(
    p1: Tuple[float, float],
    p2: Tuple[float, float],
) -> float:
    """Euclidean distance in meters between two points on the pitch."""
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


def compute_speed(
    displacement: float,
    dt_seconds: float,
    max_plausible_speed: float = 12.5,
) -> Optional[float]:
    """
    Calculate speed in m/s between two observations.
    Returns None if:
    - dt <= 0.0001
    - calculated speed exceeds maximum plausible speed threshold (jump/discontinuity).
    """
    if dt_seconds <= 1e-4:
        return None
    speed = displacement / dt_seconds
    if speed > max_plausible_speed:
        return None
    return speed


def compute_forward_progression(
    x_start: float,
    x_end: float,
    direction: AttackingDirection,
) -> Optional[float]:
    """
    Calculate forward displacement towards the opponent's goal along the length of the pitch.
    Returns positive value when progressing forward, negative when moving backward.
    Returns None if attacking direction is unknown or coordinates are invalid.
    """
    if not math.isfinite(x_start) or not math.isfinite(x_end):
        return None

    if direction == AttackingDirection.left_to_right:
        return x_end - x_start
    elif direction == AttackingDirection.right_to_left:
        return x_start - x_end
    else:
        return None


def calculate_third_distribution(
    thirds: Sequence[PitchThird],
) -> ThirdDistribution:
    """Compute percentage breakdown across pitch thirds."""
    if not thirds:
        return ThirdDistribution(defensive_pct=0.0, middle_pct=0.0, attacking_pct=0.0, unknown_pct=100.0)

    total = len(thirds)
    def_count = sum(1 for t in thirds if t == PitchThird.defensive)
    mid_count = sum(1 for t in thirds if t == PitchThird.middle)
    att_count = sum(1 for t in thirds if t == PitchThird.attacking)
    unk_count = sum(1 for t in thirds if t == PitchThird.unknown)

    return ThirdDistribution(
        defensive_pct=round((def_count / total) * 100.0, 1),
        middle_pct=round((mid_count / total) * 100.0, 1),
        attacking_pct=round((att_count / total) * 100.0, 1),
        unknown_pct=round((unk_count / total) * 100.0, 1),
    )


class SpatialAnalyticsEngine:
    """
    Deterministic engine for computing spatial metrics from tracking observations.
    """

    def __init__(self, context: Optional[MatchContextConfig] = None) -> None:
        self.context = context or MatchContextConfig()

    def get_team_direction(self, team_label: Union[TeamLabel, str]) -> AttackingDirection:
        """Resolve attacking direction for a team label."""
        val = team_label.value if isinstance(team_label, TeamLabel) else str(team_label)
        if val == TeamLabel.team_a.value:
            return self.context.team_a_direction
        elif val == TeamLabel.team_b.value:
            return self.context.team_b_direction
        else:
            return AttackingDirection.unknown

    def get_team_name(self, team_label: Union[TeamLabel, str]) -> str:
        """Resolve human-readable team name."""
        val = team_label.value if isinstance(team_label, TeamLabel) else str(team_label)
        if val == TeamLabel.team_a.value:
            return self.context.team_a_name
        elif val == TeamLabel.team_b.value:
            return self.context.team_b_name
        else:
            return "Unknown Team"

    def analyze(
        self,
        observations: Sequence[Union[TrackObservation, Dict[str, Any]]],
        job_id: str = "default",
        calibration_status: str = "calibrated",
        reprojection_error: Optional[float] = None,
    ) -> SpatialAnalyticsResult:
        """
        Run complete spatial analysis across all observations.
        """
        obs_list: List[Dict[str, Any]] = []
        for o in observations:
            if isinstance(o, TrackObservation):
                obs_list.append(o.model_dump())
            elif isinstance(o, dict):
                obs_list.append(o)
            else:
                raise TypeError(f"Expected TrackObservation or dict, got {type(o)}")

        # Sort observations by timestamp/frame_index for strict temporal consistency
        obs_list.sort(key=lambda x: (x.get("frame_index", 0), x.get("timestamp_seconds", 0.0)))

        # ── 1. Mapping Quality Diagnostics ────────────────────────────────────
        total_obs = len(obs_list)
        mapped_obs = sum(1 for o in obs_list if o.get("mapping_status") == MappingStatus.mapped.value)
        unmapped_obs = sum(1 for o in obs_list if o.get("mapping_status") == MappingStatus.unmapped.value)
        oob_obs = sum(1 for o in obs_list if o.get("mapping_status") == MappingStatus.out_of_bounds.value)
        coverage_ratio = round(mapped_obs / max(total_obs, 1), 4)

        # ── 2. Player Spatial Processing ──────────────────────────────────────
        # Group player observations by track_id
        player_obs_by_track: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
        ball_obs: List[Dict[str, Any]] = []

        for o in obs_list:
            cls_name = o.get("object_class")
            if cls_name == ObjectClass.ball.value:
                ball_obs.append(o)
            elif o.get("track_id") is not None:
                player_obs_by_track[int(o["track_id"])].append(o)

        player_summaries: List[PlayerSpatialSummary] = []
        team_observations: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        total_discontinuities = 0

        for track_id, t_obs in sorted(player_obs_by_track.items()):
            # Determine team from majority observation team label
            team_counts: Dict[str, int] = defaultdict(int)
            for o in t_obs:
                team_counts[o.get("team", TeamLabel.unknown.value)] += 1
            primary_team = max(team_counts, key=team_counts.get) if team_counts else TeamLabel.unknown.value
            direction = self.get_team_direction(primary_team)

            mapped_track_obs = [
                o for o in t_obs
                if o.get("mapping_status") == MappingStatus.mapped.value
                and o.get("pitch_x") is not None
                and o.get("pitch_y") is not None
            ]

            obs_count = len(t_obs)
            mapped_count = len(mapped_track_obs)
            map_ratio = round(mapped_count / max(obs_count, 1), 4)

            # Accumulate metrics
            total_dist = 0.0
            speeds: List[float] = []
            forward_progression_acc: Optional[float] = 0.0 if direction != AttackingDirection.unknown else None
            discontinuities = 0
            thirds_list: List[PitchThird] = []
            x_coords: List[float] = []
            y_coords: List[float] = []

            for o in mapped_track_obs:
                px = float(o["pitch_x"])
                py = float(o["pitch_y"])
                x_coords.append(px)
                y_coords.append(py)
                team_observations[primary_team].append(o)

                # Classify pitch third
                third = classify_pitch_third(
                    px,
                    direction,
                    self.context.defensive_third_boundary_meters,
                    self.context.attacking_third_boundary_meters,
                    self.context.pitch_length_meters,
                )
                thirds_list.append(third)

            # Compute step displacements between consecutive mapped observations
            for i in range(1, len(mapped_track_obs)):
                prev = mapped_track_obs[i - 1]
                curr = mapped_track_obs[i]

                dt = float(curr["timestamp_seconds"]) - float(prev["timestamp_seconds"])
                # Break chain if time gap is too large (missing observations) or non-positive
                if dt <= 0.0 or dt > self.context.max_interpolation_interval_seconds:
                    continue

                p_prev = (float(prev["pitch_x"]), float(prev["pitch_y"]))
                p_curr = (float(curr["pitch_x"]), float(curr["pitch_y"]))
                step_dist = compute_displacement(p_prev, p_curr)

                # Speed check for discontinuity
                spd = compute_speed(step_dist, dt, self.context.max_plausible_speed_mps)
                if spd is None:
                    # Discontinuity or impossible jump detected!
                    discontinuities += 1
                    continue

                # Add to total distance (ignore noise below min displacement if desired, or accumulate)
                if step_dist >= self.context.min_displacement_meters:
                    total_dist += step_dist

                speeds.append(spd)

                # Forward progression
                if direction != AttackingDirection.unknown and forward_progression_acc is not None:
                    fwd = compute_forward_progression(p_prev[0], p_curr[0], direction)
                    if fwd is not None:
                        forward_progression_acc += fwd

            total_discontinuities += discontinuities

            # Summary stats
            centroid_x = round(float(sum(x_coords) / len(x_coords)), 2) if x_coords else None
            centroid_y = round(float(sum(y_coords) / len(y_coords)), 2) if y_coords else None
            max_spd = round(max(speeds), 2) if speeds else None
            avg_spd = round(sum(speeds) / len(speeds), 2) if speeds else None
            max_spd_kmh = round(max_spd * 3.6, 1) if max_spd is not None else None
            fwd_prog = round(forward_progression_acc, 2) if forward_progression_acc is not None else None
            tot_dist = round(total_dist, 2) if mapped_count >= 2 else (0.0 if mapped_count == 1 else None)

            player_summaries.append(
                PlayerSpatialSummary(
                    track_id=track_id,
                    team=primary_team,
                    observations_count=obs_count,
                    mapped_observations_count=mapped_count,
                    mapping_ratio=map_ratio,
                    total_distance_meters=tot_dist,
                    max_speed_mps=max_spd,
                    max_speed_kmh=max_spd_kmh,
                    average_speed_mps=avg_spd,
                    forward_progression_meters=fwd_prog,
                    third_distribution=calculate_third_distribution(thirds_list),
                    centroid_pitch_x=centroid_x,
                    centroid_pitch_y=centroid_y,
                    discontinuities_detected=discontinuities,
                )
            )

        # ── 3. Team Spatial Summaries ─────────────────────────────────────────
        team_summaries: Dict[str, TeamSpatialSummary] = {}
        for t_key in (TeamLabel.team_a.value, TeamLabel.team_b.value):
            t_dir = self.get_team_direction(t_key)
            t_name = self.get_team_name(t_key)

            t_players = [p for p in player_summaries if p.team == t_key]
            active_tracks = len(t_players)
            t_obs = team_observations.get(t_key, [])
            mapped_count = len(t_obs)

            # Team total observations
            all_t_obs_count = sum(p.observations_count for p in t_players)
            coverage = round(mapped_count / max(all_t_obs_count, 1), 4)

            # Average centroid
            if t_obs:
                avg_cx = round(sum(float(o["pitch_x"]) for o in t_obs) / mapped_count, 2)
                avg_cy = round(sum(float(o["pitch_y"]) for o in t_obs) / mapped_count, 2)
            else:
                avg_cx, avg_cy = None, None

            # Team thirds
            t_thirds = [
                classify_pitch_third(
                    float(o["pitch_x"]),
                    t_dir,
                    self.context.defensive_third_boundary_meters,
                    self.context.attacking_third_boundary_meters,
                    self.context.pitch_length_meters,
                )
                for o in t_obs
            ]

            # Team total progression
            if t_dir != AttackingDirection.unknown:
                progs = [p.forward_progression_meters for p in t_players if p.forward_progression_meters is not None]
                tot_prog = round(sum(progs), 2) if progs else 0.0
            else:
                tot_prog = None

            team_summaries[t_key] = TeamSpatialSummary(
                team=t_key,
                team_name=t_name,
                attacking_direction=t_dir,
                active_player_tracks=active_tracks,
                mapped_observations_count=mapped_count,
                mapping_coverage_ratio=coverage,
                average_centroid_x=avg_cx,
                average_centroid_y=avg_cy,
                third_distribution=calculate_third_distribution(t_thirds),
                total_forward_progression_meters=tot_prog,
            )

        # ── 4. Ball Spatial Processing ────────────────────────────────────────
        ball_summary: Optional[BallSpatialSummary] = None
        if ball_obs:
            detected_ball_frames = len(ball_obs)
            mapped_ball_obs = [
                o for o in ball_obs
                if o.get("mapping_status") == MappingStatus.mapped.value
                and o.get("pitch_x") is not None
                and o.get("pitch_y") is not None
            ]
            mapped_ball_frames = len(mapped_ball_obs)
            ball_map_ratio = round(mapped_ball_frames / max(detected_ball_frames, 1), 4)

            ball_dist = 0.0
            ball_speeds: List[float] = []
            ball_thirds: List[PitchThird] = []

            for o in mapped_ball_obs:
                bx = float(o["pitch_x"])
                # Ball pitch third relative to Team A direction for canonical reference
                ball_thirds.append(
                    classify_pitch_third(
                        bx,
                        self.context.team_a_direction,
                        self.context.defensive_third_boundary_meters,
                        self.context.attacking_third_boundary_meters,
                        self.context.pitch_length_meters,
                    )
                )

            for i in range(1, len(mapped_ball_obs)):
                prev = mapped_ball_obs[i - 1]
                curr = mapped_ball_obs[i]
                dt = float(curr["timestamp_seconds"]) - float(prev["timestamp_seconds"])
                if dt <= 0.0 or dt > self.context.max_interpolation_interval_seconds:
                    continue

                bp_prev = (float(prev["pitch_x"]), float(prev["pitch_y"]))
                bp_curr = (float(curr["pitch_x"]), float(curr["pitch_y"]))
                d = compute_displacement(bp_prev, bp_curr)
                spd = compute_speed(d, dt, self.context.max_ball_speed_mps)
                if spd is not None:
                    ball_dist += d
                    ball_speeds.append(spd)

            is_reliable = mapped_ball_frames >= 5 and ball_map_ratio >= 0.3
            notes = (
                f"Ball detected in {detected_ball_frames} frames ({mapped_ball_frames} mapped). "
                f"Coverage: {ball_map_ratio * 100:.1f}%."
            )
            if not is_reliable:
                notes += " Ball detections too sparse or unmapped for tactical possession proof."

            max_b_spd = round(max(ball_speeds), 2) if ball_speeds else None
            avg_b_spd = round(sum(ball_speeds) / len(ball_speeds), 2) if ball_speeds else None
            max_b_kmh = round(max_b_spd * 3.6, 1) if max_b_spd is not None else None

            ball_summary = BallSpatialSummary(
                detected_frames=detected_ball_frames,
                mapped_frames=mapped_ball_frames,
                mapping_ratio=ball_map_ratio,
                total_distance_meters=round(ball_dist, 2) if mapped_ball_frames >= 2 else None,
                max_speed_mps=max_b_spd,
                max_speed_kmh=max_b_kmh,
                average_speed_mps=avg_b_spd,
                third_distribution=calculate_third_distribution(ball_thirds),
                is_spatially_reliable=is_reliable,
                evidence_notes=notes,
            )
        else:
            ball_summary = BallSpatialSummary(
                detected_frames=0,
                mapped_frames=0,
                mapping_ratio=0.0,
                total_distance_meters=None,
                max_speed_mps=None,
                max_speed_kmh=None,
                average_speed_mps=None,
                third_distribution=calculate_third_distribution([]),
                is_spatially_reliable=False,
                evidence_notes="No ball detections recorded in video footage.",
            )

        # ── 5. Quality Summary & Assembly ─────────────────────────────────────
        quality = MappingQualitySummary(
            total_observations=total_obs,
            mapped_observations=mapped_obs,
            unmapped_observations=unmapped_obs,
            out_of_bounds_observations=oob_obs,
            coverage_ratio=coverage_ratio,
            discontinuities_detected=total_discontinuities,
            calibration_status=calibration_status,
            mean_reprojection_error_meters=reprojection_error,
        )

        return SpatialAnalyticsResult(
            job_id=job_id,
            match_context=self.context,
            mapping_quality=quality,
            team_summaries=team_summaries,
            player_summaries=player_summaries,
            ball_summary=ball_summary,
        )
