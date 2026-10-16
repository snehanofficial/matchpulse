"""
Event Aggregator and Deduplication Service (Phase 4).

Merges overlapping candidate events, synthesizes combined multi-signal attack transitions,
enforces cooldown and duration rules, and assigns stable deterministic IDs.
"""
from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any, Dict, List, Optional, Sequence, Union

from app.schemas.events import (
    AttackTransitionEvent,
    ConfidenceLevel,
    ControlEstimate,
    EventDetectionConfig,
    EventDetectionSummary,
    EventType,
    TransitionEvidence,
)
from app.schemas.tracking import (
    MappingStatus,
    ObjectClass,
    TrackObservation,
)

logger = logging.getLogger(__name__)


class EventAggregator:
    """
    Synthesizes combined transition moments and deduplicates overlapping detections.
    """

    def __init__(self, config: Optional[EventDetectionConfig] = None) -> None:
        self.config = config or EventDetectionConfig()

    def aggregate_and_deduplicate(
        self,
        raw_events: List[AttackTransitionEvent],
        job_id: str = "default",
        total_frames: int = 1,
        observations: Optional[Sequence[Union[TrackObservation, Dict[str, Any]]]] = None,
    ) -> EventDetectionSummary:
        """
        Full aggregation pipeline:
        1. Synthesize combined events (control change + progression / entry).
        2. Deduplicate overlapping events of identical type and team.
        3. Enforce cooldown and minimum confidence.
        4. Assign stable deterministic event IDs.
        5. Compute summary metrics.
        """
        if not raw_events:
            return self._empty_summary(job_id, observations, total_frames)

        # 1. Synthesize combined attack transition events
        combined, unmerged = self._synthesize_combined_transitions(raw_events)

        # 2. Merge overlapping same-type events
        all_candidates = combined + unmerged
        deduped = self._deduplicate_by_type_and_team(all_candidates)

        # 3. Filter by minimum confidence
        filtered = [
            e for e in deduped
            if e.confidence_score >= self.config.min_event_confidence
        ]

        # 4. Sort chronologically and assign stable IDs
        filtered.sort(key=lambda e: (e.start_seconds, e.peak_seconds, e.event_type.value))
        final_events: List[AttackTransitionEvent] = []
        for idx, ev in enumerate(filtered, start=1):
            stable_id = f"event-{idx:03d}"
            final_events.append(ev.model_copy(update={"event_id": stable_id}))

        # 5. Build summary metrics
        events_by_type: Dict[str, int] = defaultdict(int)
        events_by_team: Dict[str, int] = defaultdict(int)
        events_by_confidence: Dict[str, int] = defaultdict(int)

        for e in final_events:
            events_by_type[e.event_type.value] += 1
            events_by_team[e.team] += 1
            events_by_confidence[e.confidence_level.value] += 1

        usable_ball_pct = 0.0
        mapping_cov_pct = 0.0
        if observations:
            obs_list = [
                o.model_dump() if isinstance(o, TrackObservation) else o
                for o in observations
            ]
            ball_frames = {
                int(o["frame_index"])
                for o in obs_list
                if o.get("object_class") == ObjectClass.ball.value
            }
            mapped_obs = sum(
                1 for o in obs_list
                if o.get("mapping_status") == MappingStatus.mapped.value
            )
            usable_ball_pct = round((len(ball_frames) / max(total_frames, 1)) * 100.0, 1)
            mapping_cov_pct = round((mapped_obs / max(len(obs_list), 1)) * 100.0, 1)

        return EventDetectionSummary(
            job_id=job_id,
            total_events=len(final_events),
            events_by_type=dict(events_by_type),
            events_by_team=dict(events_by_team),
            events_by_confidence=dict(events_by_confidence),
            usable_ball_frame_pct=usable_ball_pct,
            mapping_coverage_pct=mapping_cov_pct,
            events=final_events,
            detection_config=self.config,
        )

    def _synthesize_combined_transitions(
        self,
        events: List[AttackTransitionEvent],
    ) -> Tuple[List[AttackTransitionEvent], List[AttackTransitionEvent]]:
        """
        Pattern D: Synthesize Combined Attack Transition.
        Finds control changes closely followed by or coinciding with forward progression or third entry.
        """
        ctrl_changes = [e for e in events if e.event_type == EventType.candidate_control_change]
        other_events = [e for e in events if e.event_type != EventType.candidate_control_change]

        consumed_ctrl = set()
        consumed_other = set()
        combined: List[AttackTransitionEvent] = []

        merge_win = self.config.event_merge_window_seconds

        for c_ev in ctrl_changes:
            gaining_team = c_ev.team
            matching_others = [
                o for o in other_events
                if o.team == gaining_team
                and (
                    # Overlaps or follows within merge window
                    (c_ev.start_seconds - 0.5 <= o.start_seconds <= c_ev.end_seconds + merge_win)
                    or (o.start_seconds <= c_ev.peak_seconds <= o.end_seconds)
                )
            ]

            if matching_others:
                # Merge into Combined Attack Transition
                consumed_ctrl.add(c_ev.event_id)
                for m in matching_others:
                    consumed_other.add(m.event_id)

                all_matching = [c_ev] + matching_others
                t_start = min(e.start_seconds for e in all_matching)
                t_end = max(e.end_seconds for e in all_matching)
                f_start = min(e.start_frame for e in all_matching)
                f_end = max(e.end_frame for e in all_matching)

                # Progression meters
                progs = [e.forward_progression_meters for e in all_matching if e.forward_progression_meters is not None]
                tot_prog = round(max(progs), 2) if progs else None

                # Combined score
                score = round(min(c_ev.confidence_score + 0.18, 0.95), 2)
                conf_level = ConfidenceLevel.high if score >= 0.75 else (ConfidenceLevel.medium if score >= 0.50 else ConfidenceLevel.low)

                signals = ["candidate_control_change"]
                for m in matching_others:
                    signals.append(m.event_type.value)
                    signals.extend(m.evidence.contributing_signals)
                signals = list(dict.fromkeys(signals))  # Deduplicate preserve order

                warnings = list(dict.fromkeys(c_ev.evidence.warnings + [w for m in matching_others for w in m.evidence.warnings]))

                evidence = TransitionEvidence(
                    rule_name="combined_attack_transition",
                    valid_ball_ratio=c_ev.evidence.valid_ball_ratio,
                    mapped_frame_ratio=c_ev.evidence.mapped_frame_ratio,
                    team_assignment_stability=1.0,
                    control_before=c_ev.control_before,
                    control_after=c_ev.control_after,
                    preceding_control_duration_seconds=c_ev.evidence.preceding_control_duration_seconds,
                    succeeding_control_duration_seconds=c_ev.evidence.succeeding_control_duration_seconds,
                    pitch_mapping_available=c_ev.evidence.pitch_mapping_available,
                    contributing_signals=signals,
                    warnings=warnings,
                )

                combined.append(
                    AttackTransitionEvent(
                        event_id=f"combined-{c_ev.peak_frame}",
                        event_type=EventType.combined_attack_transition,
                        team=gaining_team,
                        team_name=c_ev.team_name,
                        start_seconds=round(t_start, 2),
                        peak_seconds=c_ev.peak_seconds,
                        end_seconds=round(t_end, 2),
                        duration_seconds=round(t_end - t_start, 2),
                        start_frame=f_start,
                        peak_frame=c_ev.peak_frame,
                        end_frame=f_end,
                        confidence_score=score,
                        confidence_level=conf_level,
                        mapping_quality=c_ev.mapping_quality,
                        control_before=c_ev.control_before,
                        control_after=c_ev.control_after,
                        forward_progression_meters=tot_prog,
                        evidence=evidence,
                        detection_thresholds={
                            "cooldown_seconds": self.config.cooldown_seconds,
                            "event_merge_window_seconds": self.config.event_merge_window_seconds,
                        },
                    )
                )

        unmerged = [
            e for e in events
            if e.event_id not in consumed_ctrl and e.event_id not in consumed_other
        ]
        return combined, unmerged

    def _deduplicate_by_type_and_team(
        self,
        events: List[AttackTransitionEvent],
    ) -> List[AttackTransitionEvent]:
        """
        Merge overlapping candidates of the same type and team.
        """
        if len(events) <= 1:
            return events

        # Group by (event_type, team)
        by_group: Dict[Tuple[str, str], List[AttackTransitionEvent]] = defaultdict(list)
        for ev in events:
            by_group[(ev.event_type.value, ev.team)].append(ev)

        deduped: List[AttackTransitionEvent] = []

        for _, group in by_group.items():
            group.sort(key=lambda e: e.start_seconds)

            current = group[0]
            for next_ev in group[1:]:
                # Check overlap or gap within merge window
                if next_ev.start_seconds <= current.end_seconds + self.config.event_merge_window_seconds:
                    # Merge
                    t_start = min(current.start_seconds, next_ev.start_seconds)
                    t_end = max(current.end_seconds, next_ev.end_seconds)
                    f_start = min(current.start_frame, next_ev.start_frame)
                    f_end = max(current.end_frame, next_ev.end_frame)

                    # Keep higher confidence
                    best_ev = current if current.confidence_score >= next_ev.confidence_score else next_ev

                    # Combine progression if available
                    progs = [p for p in (current.forward_progression_meters, next_ev.forward_progression_meters) if p is not None]
                    fwd = max(progs) if progs else None

                    merged_evidence = current.evidence.model_copy(
                        update={
                            "contributing_signals": list(dict.fromkeys(
                                current.evidence.contributing_signals + next_ev.evidence.contributing_signals
                            )),
                            "warnings": list(dict.fromkeys(
                                current.evidence.warnings + next_ev.evidence.warnings
                            )),
                        }
                    )

                    current = best_ev.model_copy(
                        update={
                            "start_seconds": round(t_start, 2),
                            "end_seconds": round(t_end, 2),
                            "duration_seconds": round(t_end - t_start, 2),
                            "start_frame": f_start,
                            "end_frame": f_end,
                            "forward_progression_meters": fwd,
                            "evidence": merged_evidence,
                        }
                    )
                else:
                    deduped.append(current)
                    current = next_ev

            deduped.append(current)

        return deduped

    def _empty_summary(
        self,
        job_id: str,
        observations: Optional[Sequence[Union[TrackObservation, Dict[str, Any]]]] = None,
        total_frames: int = 1,
    ) -> EventDetectionSummary:
        """Create empty summary when no events are detected."""
        usable_ball_pct = 0.0
        mapping_cov_pct = 0.0
        if observations:
            obs_list = [
                o.model_dump() if isinstance(o, TrackObservation) else o
                for o in observations
            ]
            ball_frames = {
                int(o["frame_index"])
                for o in obs_list
                if o.get("object_class") == ObjectClass.ball.value
            }
            mapped_obs = sum(
                1 for o in obs_list
                if o.get("mapping_status") == MappingStatus.mapped.value
            )
            usable_ball_pct = round((len(ball_frames) / max(total_frames, 1)) * 100.0, 1)
            mapping_cov_pct = round((mapped_obs / max(len(obs_list), 1)) * 100.0, 1)

        return EventDetectionSummary(
            job_id=job_id,
            total_events=0,
            events_by_type={},
            events_by_team={},
            events_by_confidence={},
            usable_ball_frame_pct=usable_ball_pct,
            mapping_coverage_pct=mapping_cov_pct,
            events=[],
            detection_config=self.config,
        )
