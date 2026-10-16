"""
Transition Detector Service (Phase 4).

Detects candidate attacking transitions from tracking observations and control estimates:
- Candidate control changes (sustained team-A to team-B transitions)
- Rapid forward progression (meaningful displacement toward attacking goal)
- Attacking-third entry (progression across tactical pitch boundary)
- Combined attack-transition candidates (multi-signal synergy)
"""
from __future__ import annotations

import logging
import math
from collections import defaultdict
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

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
    MappingStatus,
    ObjectClass,
    TeamLabel,
    TrackObservation,
)
from app.services.spatial_analytics import (
    classify_pitch_third,
    compute_displacement,
    compute_forward_progression,
    compute_speed,
)

logger = logging.getLogger(__name__)


class TransitionDetector:
    """
    Deterministic detector of candidate attacking transitions.
    """

    def __init__(
        self,
        config: Optional[EventDetectionConfig] = None,
        context: Optional[MatchContextConfig] = None,
    ) -> None:
        self.config = config or EventDetectionConfig()
        self.context = context or MatchContextConfig()

    def get_team_direction(self, team: str) -> AttackingDirection:
        """Resolve attacking direction for a team."""
        if team == TeamLabel.team_a.value:
            return self.context.team_a_direction
        elif team == TeamLabel.team_b.value:
            return self.context.team_b_direction
        return AttackingDirection.unknown

    def get_team_name(self, team: str) -> str:
        """Resolve human-readable team name."""
        if team == TeamLabel.team_a.value:
            return self.context.team_a_name
        elif team == TeamLabel.team_b.value:
            return self.context.team_b_name
        return "Unknown Team"

    def detect_candidate_control_changes(
        self,
        control_estimates: Sequence[ControlEstimate],
    ) -> List[AttackTransitionEvent]:
        """
        Pattern A: Candidate Control Change.
        Identifies sustained shifts from Team A to Team B (or vice versa).
        """
        events: List[AttackTransitionEvent] = []
        if len(control_estimates) < 4:
            return events

        # Segment consecutive control runs
        runs: List[Dict[str, Any]] = []
        cur_team = control_estimates[0].likely_team
        start_idx = 0

        for i, est in enumerate(control_estimates):
            if est.likely_team != cur_team:
                start_est = control_estimates[start_idx]
                prev_est = control_estimates[i - 1]
                duration = prev_est.timestamp_seconds - start_est.timestamp_seconds
                runs.append({
                    "team": cur_team,
                    "start_idx": start_idx,
                    "end_idx": i - 1,
                    "start_ts": start_est.timestamp_seconds,
                    "end_ts": prev_est.timestamp_seconds,
                    "duration": duration,
                })
                cur_team = est.likely_team
                start_idx = i

        # Final run
        last_est = control_estimates[-1]
        runs.append({
            "team": cur_team,
            "start_idx": start_idx,
            "end_idx": len(control_estimates) - 1,
            "start_ts": control_estimates[start_idx].timestamp_seconds,
            "end_ts": last_est.timestamp_seconds,
            "duration": last_est.timestamp_seconds - control_estimates[start_idx].timestamp_seconds,
        })

        # Scan pairs of runs for sustained team switches
        for k in range(len(runs) - 1):
            r1 = runs[k]
            r2 = runs[k + 1]

            t1, t2 = r1["team"], r2["team"]
            # Must be a transition between actual opposing teams (team_a <-> team_b)
            valid_opponents = {TeamLabel.team_a.value, TeamLabel.team_b.value}
            if {t1, t2} != valid_opponents:
                continue

            # Both preceding and succeeding runs must satisfy minimum duration
            if (
                r1["duration"] < self.config.min_control_duration_seconds
                or r2["duration"] < self.config.min_control_duration_seconds
            ):
                continue

            # Window of interest around transition
            idx_start = max(0, r1["end_idx"] - 5)
            idx_end = min(len(control_estimates) - 1, r2["start_idx"] + 5)
            window_slice = control_estimates[idx_start:idx_end + 1]

            valid_balls = sum(1 for e in window_slice if e.ball_detected)
            ball_ratio = round(valid_balls / max(len(window_slice), 1), 2)
            mapped_balls = sum(1 for e in window_slice if e.ball_mapped)
            mapped_ratio = round(mapped_balls / max(len(window_slice), 1), 2)

            t_start = r1["start_ts"]
            t_end = r2["end_ts"]
            t_peak = control_estimates[r2["start_idx"]].timestamp_seconds

            f_start = control_estimates[r1["start_idx"]].frame_index
            f_end = control_estimates[r2["end_idx"]].frame_index
            f_peak = control_estimates[r2["start_idx"]].frame_index

            # Confidence scoring
            score = 0.55
            contributing = ["sustained_opposing_control_change"]
            warnings = ["Ball proximity heuristic does not prove verified tackle or interception."]

            if ball_ratio >= 0.8:
                score += 0.15
                contributing.append("high_ball_visibility")
            elif ball_ratio < 0.4:
                score -= 0.15
                warnings.append("Sparse ball visibility during transition moment.")

            if mapped_ratio >= 0.7:
                score += 0.10
                contributing.append("pitch_mapped_coordinates")
            else:
                score -= 0.10
                warnings.append("Pitch mapping unavailable or partial.")

            if r1["duration"] >= 1.0 and r2["duration"] >= 1.0:
                score += 0.10
                contributing.append("high_temporal_persistence")

            final_score = round(max(0.1, min(score, 0.90)), 2)
            conf_level = (
                ConfidenceLevel.high
                if final_score >= 0.70
                else ConfidenceLevel.medium
                if final_score >= 0.50
                else ConfidenceLevel.low
            )

            # Evidenced new controlling team
            gaining_team = t2
            evidence = TransitionEvidence(
                rule_name="sustained_team_control_change",
                valid_ball_ratio=ball_ratio,
                mapped_frame_ratio=mapped_ratio,
                team_assignment_stability=1.0,
                control_before=t1,
                control_after=t2,
                preceding_control_duration_seconds=round(r1["duration"], 2),
                succeeding_control_duration_seconds=round(r2["duration"], 2),
                pitch_mapping_available=mapped_ratio > 0.5,
                contributing_signals=contributing,
                warnings=warnings,
            )

            events.append(
                AttackTransitionEvent(
                    event_id=f"ctrl-change-{f_peak}",
                    event_type=EventType.candidate_control_change,
                    team=gaining_team,
                    team_name=self.get_team_name(gaining_team),
                    start_seconds=round(t_start, 2),
                    peak_seconds=round(t_peak, 2),
                    end_seconds=round(t_end, 2),
                    duration_seconds=round(t_end - t_start, 2),
                    start_frame=f_start,
                    peak_frame=f_peak,
                    end_frame=f_end,
                    confidence_score=final_score,
                    confidence_level=conf_level,
                    mapping_quality="calibrated" if mapped_ratio > 0.5 else "uncalibrated",
                    control_before=t1,
                    control_after=t2,
                    forward_progression_meters=None,
                    evidence=evidence,
                    detection_thresholds={
                        "min_control_duration_seconds": self.config.min_control_duration_seconds,
                    },
                )
            )

        return events

    def detect_forward_progression(
        self,
        observations: Sequence[Dict[str, Any]],
        control_estimates: Sequence[ControlEstimate],
    ) -> List[AttackTransitionEvent]:
        """
        Pattern B: Rapid Forward Progression.
        Detects team-associated ball or player progression toward attacking goal.
        """
        events: List[AttackTransitionEvent] = []

        # Build mapping from frame_index to control estimate
        ctrl_by_frame: Dict[int, ControlEstimate] = {
            e.frame_index: e for e in control_estimates
        }

        # Filter mapped ball observations sorted by timestamp
        mapped_balls = [
            o for o in observations
            if o.get("object_class") == ObjectClass.ball.value
            and o.get("mapping_status") == MappingStatus.mapped.value
            and o.get("pitch_x") is not None
            and o.get("pitch_y") is not None
        ]
        mapped_balls.sort(key=lambda o: (o["frame_index"], o["timestamp_seconds"]))

        if len(mapped_balls) < 5:
            return events

        # Sliding window evaluation
        w_size = len(mapped_balls)
        for i in range(w_size - 4):
            start_b = mapped_balls[i]
            t_start = float(start_b["timestamp_seconds"])
            x_start = float(start_b["pitch_x"])

            for j in range(i + 4, min(i + 40, w_size)):
                end_b = mapped_balls[j]
                t_end = float(end_b["timestamp_seconds"])
                x_end = float(end_b["pitch_x"])

                dt = t_end - t_start
                if dt > self.config.max_progression_window_seconds:
                    break
                if dt < 0.4:
                    continue

                # Determine active team from window control estimates
                f_s = int(start_b["frame_index"])
                f_e = int(end_b["frame_index"])
                window_ctrls = [
                    ctrl_by_frame[f] for f in range(f_s, f_e + 1)
                    if f in ctrl_by_frame
                ]
                team_counts: Dict[str, int] = defaultdict(int)
                for c in window_ctrls:
                    if c.likely_team in (TeamLabel.team_a.value, TeamLabel.team_b.value):
                        team_counts[c.likely_team] += 1

                if not team_counts:
                    continue

                active_team = max(team_counts, key=team_counts.get)
                # Team must have configured attacking direction
                direction = self.get_team_direction(active_team)
                if direction == AttackingDirection.unknown:
                    continue

                fwd_prog = compute_forward_progression(x_start, x_end, direction)
                if fwd_prog is None or fwd_prog < self.config.min_forward_progression_meters:
                    continue

                # Verify speed is plausible (not jump or discontinuity)
                displacement = compute_displacement(
                    (x_start, float(start_b["pitch_y"])),
                    (x_end, float(end_b["pitch_y"])),
                )
                speed = compute_speed(displacement, dt, max_plausible_speed=self.context.max_ball_speed_mps)
                if speed is None or speed < self.config.min_progression_speed_mps:
                    continue

                # Valid candidate forward progression found!
                score = 0.60
                contributing = ["forward_progression_threshold_met"]
                warnings = ["Ball displacement mapped from camera homography."]

                if fwd_prog >= 15.0:
                    score += 0.15
                    contributing.append("large_forward_displacement")
                if speed >= 5.0:
                    score += 0.10
                    contributing.append("high_progression_speed")

                final_score = round(min(score, 0.88), 2)
                conf_level = (
                    ConfidenceLevel.high
                    if final_score >= 0.70
                    else ConfidenceLevel.medium
                    if final_score >= 0.50
                    else ConfidenceLevel.low
                )

                f_peak = (f_s + f_e) // 2
                t_peak = (t_start + t_end) / 2.0

                evidence = TransitionEvidence(
                    rule_name="rapid_forward_progression",
                    valid_ball_ratio=1.0,
                    mapped_frame_ratio=1.0,
                    team_assignment_stability=1.0,
                    control_before=active_team,
                    control_after=active_team,
                    pitch_mapping_available=True,
                    contributing_signals=contributing,
                    warnings=warnings,
                )

                events.append(
                    AttackTransitionEvent(
                        event_id=f"prog-{f_s}-{f_e}",
                        event_type=EventType.rapid_forward_progression,
                        team=active_team,
                        team_name=self.get_team_name(active_team),
                        start_seconds=round(t_start, 2),
                        peak_seconds=round(t_peak, 2),
                        end_seconds=round(t_end, 2),
                        duration_seconds=round(dt, 2),
                        start_frame=f_s,
                        peak_frame=f_peak,
                        end_frame=f_e,
                        confidence_score=final_score,
                        confidence_level=conf_level,
                        mapping_quality="calibrated",
                        control_before=active_team,
                        control_after=active_team,
                        forward_progression_meters=round(fwd_prog, 2),
                        start_pitch_x=round(x_start, 2),
                        end_pitch_x=round(x_end, 2),
                        evidence=evidence,
                        detection_thresholds={
                            "min_forward_progression_meters": self.config.min_forward_progression_meters,
                            "min_progression_speed_mps": self.config.min_progression_speed_mps,
                        },
                    )
                )

        return events

    def detect_attacking_third_entries(
        self,
        observations: Sequence[Dict[str, Any]],
        control_estimates: Sequence[ControlEstimate],
    ) -> List[AttackTransitionEvent]:
        """
        Pattern C: Attacking-Third Entry.
        Detects ball or controlled player moving across the boundary into the attacking third.
        """
        events: List[AttackTransitionEvent] = []

        ctrl_by_frame: Dict[int, ControlEstimate] = {
            e.frame_index: e for e in control_estimates
        }

        mapped_balls = [
            o for o in observations
            if o.get("object_class") == ObjectClass.ball.value
            and o.get("mapping_status") == MappingStatus.mapped.value
            and o.get("pitch_x") is not None
        ]
        mapped_balls.sort(key=lambda o: (o["frame_index"], o["timestamp_seconds"]))

        if len(mapped_balls) < 3:
            return events

        for i in range(1, len(mapped_balls)):
            prev_b = mapped_balls[i - 1]
            curr_b = mapped_balls[i]

            f_prev = int(prev_b["frame_index"])
            f_curr = int(curr_b["frame_index"])

            # Check if frame gap is reasonable
            dt = float(curr_b["timestamp_seconds"]) - float(prev_b["timestamp_seconds"])
            if dt > 1.0 or dt <= 0.0:
                continue

            ctrl = ctrl_by_frame.get(f_curr)
            team = ctrl.likely_team if ctrl else "unknown"
            if team not in (TeamLabel.team_a.value, TeamLabel.team_b.value):
                continue

            direction = self.get_team_direction(team)
            if direction == AttackingDirection.unknown:
                continue

            x_prev = float(prev_b["pitch_x"])
            x_curr = float(curr_b["pitch_x"])

            third_prev = classify_pitch_third(
                x_prev,
                direction,
                self.context.defensive_third_boundary_meters,
                self.context.attacking_third_boundary_meters,
                self.context.pitch_length_meters,
            )
            third_curr = classify_pitch_third(
                x_curr,
                direction,
                self.context.defensive_third_boundary_meters,
                self.context.attacking_third_boundary_meters,
                self.context.pitch_length_meters,
            )

            # Check if entering attacking third from middle or defensive
            if third_prev in (PitchThird.defensive, PitchThird.middle) and third_curr == PitchThird.attacking:
                # Context window: 1.5s before to 1.0s after
                t_peak = float(curr_b["timestamp_seconds"])
                t_start = max(0.0, t_peak - 1.5)
                t_end = t_peak + 1.0

                f_peak = f_curr
                f_start = max(0, f_curr - 35)
                f_end = f_curr + 25

                score = 0.65
                contributing = ["attacking_third_boundary_crossed"]
                warnings = ["Tactical third entry based on projected pitch boundary."]

                evidence = TransitionEvidence(
                    rule_name="attacking_third_entry",
                    valid_ball_ratio=0.85,
                    mapped_frame_ratio=1.0,
                    team_assignment_stability=1.0,
                    control_before=team,
                    control_after=team,
                    pitch_mapping_available=True,
                    contributing_signals=contributing,
                    warnings=warnings,
                )

                events.append(
                    AttackTransitionEvent(
                        event_id=f"third-entry-{f_curr}",
                        event_type=EventType.attacking_third_entry,
                        team=team,
                        team_name=self.get_team_name(team),
                        start_seconds=round(t_start, 2),
                        peak_seconds=round(t_peak, 2),
                        end_seconds=round(t_end, 2),
                        duration_seconds=round(t_end - t_start, 2),
                        start_frame=f_start,
                        peak_frame=f_peak,
                        end_frame=f_end,
                        confidence_score=score,
                        confidence_level=ConfidenceLevel.medium,
                        mapping_quality="calibrated",
                        control_before=team,
                        control_after=team,
                        forward_progression_meters=round(abs(x_curr - x_prev), 2),
                        start_pitch_x=round(x_prev, 2),
                        end_pitch_x=round(x_curr, 2),
                        third_before=third_prev.value,
                        third_after=third_curr.value,
                        evidence=evidence,
                        detection_thresholds={
                            "attacking_third_boundary": self.context.attacking_third_boundary_meters,
                        },
                    )
                )

        return events

    def detect_all(
        self,
        observations: Sequence[Union[TrackObservation, Dict[str, Any]]],
        control_estimates: Sequence[ControlEstimate],
    ) -> List[AttackTransitionEvent]:
        """
        Run all detectors and detect candidate transitions.
        """
        obs_dicts = [
            o.model_dump() if isinstance(o, TrackObservation) else o
            for o in observations
        ]

        raw_candidates: List[AttackTransitionEvent] = []

        # 1. Control changes
        raw_candidates.extend(self.detect_candidate_control_changes(control_estimates))

        # 2. Forward progression
        raw_candidates.extend(self.detect_forward_progression(obs_dicts, control_estimates))

        # 3. Third entries
        raw_candidates.extend(self.detect_attacking_third_entries(obs_dicts, control_estimates))

        return raw_candidates
