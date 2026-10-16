"""
Core Phase-1 tracking pipeline.

Orchestrates:
  1. Video validation and metadata extraction.
  2. Team classifier warm-up on the first N seconds.
  3. Frame-by-frame player detection + tracking + team classification.
  4. Ball detection (per frame, no ID tracking).
  5. Annotated video rendering with boxes, IDs, labels, movement trails.
  6. JSON observation export.

Designed to run in a background thread (blocking I/O).
Progress is reported via a callback so the API can poll it.
"""
from __future__ import annotations

import json
import logging
import math
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np

from app.core.config import settings
from app.schemas.tracking import (
    BoundingBox,
    JobRecord,
    JobStatus,
    MappingStatus,
    ObjectClass,
    PitchCalibration,
    TeamLabel,
    TrackObservation,
    TrackingSummary,
    VideoMetadata,
)
from app.services.pitch_detector import PitchDetector
from app.services.pitch_mapper import PitchMapper, compute_anchor

from app.services.detector import (
    BALL_CLASS_ID,
    GOALKEEPER_CLASS_ID,
    PLAYER_CLASS_ID,
    REFEREE_CLASS_ID,
    DetectionResult,
    FootballDetector,
)
from app.services.team_classifier import TeamClassifier
from app.services.tracker import PlayerTracker
from app.services.video_io import (
    VideoValidationError,
    create_video_writer,
    ensure_browser_compatible_video,
    iter_frames,
    validate_and_get_metadata,
)

logger = logging.getLogger(__name__)

# ── Colour palette (BGR) ──────────────────────────────────────────────────────
_TEAM_A_COLOR   = (255,  20, 147)   # deep pink
_TEAM_B_COLOR   = (  0, 191, 255)   # deep sky blue
_UNKNOWN_COLOR  = (200, 200, 200)   # light grey
_REFEREE_COLOR  = (  0, 165, 255)   # orange
_BALL_COLOR     = ( 57, 255, 20)    # neon green
_TRAIL_ALPHA    = 0.6

_CLASS_ID_TO_OBJECT_CLASS = {
    BALL_CLASS_ID:       ObjectClass.ball,
    GOALKEEPER_CLASS_ID: ObjectClass.goalkeeper,
    PLAYER_CLASS_ID:     ObjectClass.player,
    REFEREE_CLASS_ID:    ObjectClass.referee,
}

ProgressCallback = Callable[[int, str], None]  # (percent, stage)


# ── Annotation helpers ────────────────────────────────────────────────────────

def _team_color(team: TeamLabel) -> Tuple[int, int, int]:
    if team == TeamLabel.team_a:
        return _TEAM_A_COLOR
    if team == TeamLabel.team_b:
        return _TEAM_B_COLOR
    return _UNKNOWN_COLOR


def _draw_trails(
    frame: np.ndarray,
    trails: Dict[int, deque],
    team_map: Dict[int, TeamLabel],
) -> np.ndarray:
    overlay = frame.copy()
    for track_id, positions in trails.items():
        pts = list(positions)
        color = _team_color(team_map.get(track_id, TeamLabel.unknown))
        for i in range(1, len(pts)):
            alpha = i / len(pts)
            thickness = max(1, int(2 * alpha))
            cv2.line(overlay, pts[i - 1], pts[i], color, thickness)
    return cv2.addWeighted(overlay, _TRAIL_ALPHA, frame, 1 - _TRAIL_ALPHA, 0)


def _annotate_frame(
    frame: np.ndarray,
    tracked_players: "sv.Detections",
    ball_dets: "sv.Detections",
    team_assignments: Dict[int, TeamLabel],
    trails: Dict[int, deque],
    team_map: Dict[int, TeamLabel],
    class_id_array: np.ndarray,
) -> np.ndarray:
    """Draw all annotations on a copy of the frame."""
    out = _draw_trails(frame.copy(), trails, team_map)

    # --- Players, goalkeepers, referees ───────────────────────────────────────
    for i in range(len(tracked_players)):
        x1, y1, x2, y2 = tracked_players.xyxy[i].astype(int)
        track_id = int(tracked_players.tracker_id[i]) if tracked_players.tracker_id is not None else -1
        cls_id = int(tracked_players.class_id[i]) if tracked_players.class_id is not None else PLAYER_CLASS_ID

        if cls_id == REFEREE_CLASS_ID:
            color = _REFEREE_COLOR
            label = f"REF"
        else:
            team = team_assignments.get(track_id, TeamLabel.unknown)
            color = _team_color(team)
            short = "GK" if cls_id == GOALKEEPER_CLASS_ID else "P"
            team_str = team.value.replace("team_", "T")
            label = f"{short}#{track_id} {team_str}" if track_id >= 0 else short

        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        # Label background
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.rectangle(out, (x1, y1 - th - 6), (x1 + tw + 4, y1), color, -1)
        cv2.putText(out, label, (x1 + 2, y1 - 3),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

    # --- Ball ─────────────────────────────────────────────────────────────────
    for i in range(len(ball_dets)):
        x1, y1, x2, y2 = ball_dets.xyxy[i].astype(int)
        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        radius = max(6, (x2 - x1) // 2 + 4)
        cv2.circle(out, (cx, cy), radius, _BALL_COLOR, 2)
        cv2.circle(out, (cx, cy), 3, _BALL_COLOR, -1)

    return out


# ── Main pipeline ─────────────────────────────────────────────────────────────

def run_pipeline(
    video_path: Path,
    output_video_path: Path,
    observations_path: Path,
    job: JobRecord,
    progress_cb: Optional[ProgressCallback] = None,
    max_frames: Optional[int] = None,
    pitch_mapper: Optional[PitchMapper] = None,
    calibration: Optional[Union[PitchCalibration, Path, dict, str]] = None,
    enable_auto_pitch: bool = True,
) -> TrackingSummary:
    """
    Full Phase 1 & 2 pipeline. Blocking; run in a thread pool.

    Mutates `job.status` as it progresses.
    Raises on fatal errors — caller sets job.status = failed.
    """
    import supervision as sv  # imported here so tests can mock at module level

    def _progress(pct: int, stage: str) -> None:
        job.progress = pct
        job.stage = stage
        if progress_cb:
            progress_cb(pct, stage)

    _progress(0, "validating")
    metadata = validate_and_get_metadata(video_path)
    logger.info(
        "Video: %dx%d @ %.2f fps, %s frames, %.1fs",
        metadata.width, metadata.height, metadata.fps,
        metadata.frame_count, metadata.duration_seconds,
    )

    # ── Initialise models ─────────────────────────────────────────────────────
    _progress(2, "loading_models")
    detector = FootballDetector(
        models_dir=settings.MODELS_DIR,
        player_model_url=settings.PLAYER_MODEL_URL,
        ball_model_url=settings.BALL_MODEL_URL,
        conf_threshold=settings.DETECTION_CONF,
    )
    tracker = PlayerTracker(fps=metadata.fps)

    # ── Pitch calibration setup ───────────────────────────────────────────────
    active_mapper: Optional[PitchMapper] = None
    if calibration is not None:
        try:
            if isinstance(calibration, (str, Path)):
                active_mapper = PitchMapper.load_json(calibration)
            elif isinstance(calibration, PitchCalibration):
                active_mapper = PitchMapper.from_correspondences(calibration.points)
            elif isinstance(calibration, dict):
                active_mapper = PitchMapper.from_correspondences(calibration.get("points", []))
        except Exception as e:
            logger.warning("Failed to initialize pitch mapper from calibration: %s", e)
    elif pitch_mapper is not None:
        active_mapper = pitch_mapper

    pitch_detector: Optional[PitchDetector] = None
    if active_mapper is None and enable_auto_pitch and settings.PITCH_MODEL_PATH.exists():
        try:
            pitch_detector = PitchDetector(settings.PITCH_MODEL_PATH)
        except Exception as e:
            logger.warning("PitchDetector could not be initialized: %s", e)

    # ── Team classifier warm-up (first ~2 s) ──────────────────────────────────
    _progress(5, "team_warmup")
    WARMUP_SECONDS = 2.0
    warmup_frames = int(WARMUP_SECONDS * metadata.fps / settings.FRAME_STRIDE)
    warmup_crops: List[np.ndarray] = []

    resize_w = settings.INFERENCE_WIDTH

    for _, _, frame in iter_frames(
        video_path,
        stride=settings.FRAME_STRIDE,
        max_frames=warmup_frames,
        resize_width=resize_w,
    ):
        result = detector.detect(frame)
        player_dets = result.player_mask(PLAYER_CLASS_ID)
        for xyxy in player_dets.xyxy:
            x1, y1, x2, y2 = xyxy.astype(int)
            crop = frame[max(0, y1):y2, max(0, x1):x2]
            if crop.size > 0:
                warmup_crops.append(crop)

        # Attempt pitch calibration during warmup if not yet calibrated
        if active_mapper is None and pitch_detector is not None:
            cal_mapper = pitch_detector.calibrate_frame(frame)
            if cal_mapper.is_valid:
                active_mapper = cal_mapper
                logger.info("Pitch calibration established during warmup (error=%.2fm)", active_mapper.reprojection_error or 0.0)

    team_clf = TeamClassifier(min_crops=settings.TEAM_MIN_CROPS)
    team_clf_fitted = team_clf.fit(warmup_crops)
    if not team_clf_fitted:
        logger.warning("Team classifier not fitted — all teams will be 'unknown'.")

    # ── Main processing pass ──────────────────────────────────────────────────
    _progress(10, "processing")
    tracker.reset()

    total_frames = metadata.frame_count or 9999999
    observations: List[dict] = []
    trails: Dict[int, deque] = defaultdict(lambda: deque(maxlen=settings.TRAIL_LENGTH))
    team_map: Dict[int, TeamLabel] = {}      # track_id -> last-known team
    team_assignments: Dict[int, TeamLabel] = {}
    track_team_evidence: Dict[int, Dict[TeamLabel, float]] = defaultdict(
        lambda: {TeamLabel.team_a: 0.0, TeamLabel.team_b: 0.0, TeamLabel.unknown: 0.0}
    )
    track_last_assigned_team: Dict[int, TeamLabel] = {}


    frame_writer: Optional[cv2.VideoWriter] = None
    output_video_path.parent.mkdir(parents=True, exist_ok=True)

    # Scale for resize
    if resize_w:
        scale = resize_w / metadata.width
        out_w = resize_w
        out_h = int(metadata.height * scale)
    else:
        out_w, out_h = metadata.width, metadata.height

    start_time = time.time()
    frames_processed = 0
    ball_detected_frames = 0

    player_track_ids: set = set()
    team_counts = {TeamLabel.team_a: 0, TeamLabel.team_b: 0, TeamLabel.unknown: 0}

    for frame_idx, ts, frame in iter_frames(
        video_path,
        stride=settings.FRAME_STRIDE,
        max_frames=max_frames,
        resize_width=resize_w,
    ):

        frames_processed += 1

        # Progress update every 50 frames
        if frames_processed % 50 == 0:
            pct = min(90, 10 + int(80 * frame_idx / max(total_frames, 1)))
            elapsed = time.time() - start_time
            _progress(pct, f"processing (frame {frame_idx})")

        # --- Detection ─────────────────────────────────────────────────────
        result = detector.detect(frame)

        # --- Tracking ──────────────────────────────────────────────────────
        tracked = tracker.update(result.players)

        # --- Team classification with track-level hysteresis ───────────────
        if len(tracked) > 0 and tracked.tracker_id is not None:
            for i in range(len(tracked)):
                tid = int(tracked.tracker_id[i])
                cls_id = int(tracked.class_id[i])
                x1, y1, x2, y2 = tracked.xyxy[i].astype(int)
                crop = frame[max(0, y1):y2, max(0, x1):x2]

                if cls_id == REFEREE_CLASS_ID:
                    team = TeamLabel.unknown
                elif team_clf_fitted and crop.size > 0:
                    cluster, conf = team_clf.predict_with_confidence(crop)
                    if cluster in (0, 1):
                        cand = TeamLabel.team_a if cluster == 0 else TeamLabel.team_b
                        weight = max(conf, 0.25)
                        track_team_evidence[tid][cand] += weight

                    # Resolve team with hysteresis
                    ev_a = track_team_evidence[tid][TeamLabel.team_a]
                    ev_b = track_team_evidence[tid][TeamLabel.team_b]

                    prev_assigned = track_last_assigned_team.get(tid)
                    if prev_assigned is None:
                        if ev_a > ev_b:
                            team = TeamLabel.team_a
                        elif ev_b > ev_a:
                            team = TeamLabel.team_b
                        else:
                            team = TeamLabel.unknown
                    else:
                        # Require a clear margin of contrary evidence before switching
                        if prev_assigned == TeamLabel.team_a and ev_b > ev_a * 1.5 + 2.0:
                            team = TeamLabel.team_b
                        elif prev_assigned == TeamLabel.team_b and ev_a > ev_b * 1.5 + 2.0:
                            team = TeamLabel.team_a
                        else:
                            team = prev_assigned
                else:
                    team = track_last_assigned_team.get(tid, TeamLabel.unknown)

                if team != TeamLabel.unknown:
                    track_last_assigned_team[tid] = team

                team_assignments[tid] = team
                team_map[tid] = team
                player_track_ids.add(tid)
                team_counts[team] += 1

                # Update trail
                cx = (x1 + x2) // 2
                cy = (y1 + y2) // 2
                trails[tid].append((cx, cy))

        # Dynamic calibration update per frame with temporal continuity
        current_mapper = active_mapper
        if pitch_detector is not None:
            dyn_mapper = pitch_detector.calibrate_frame(frame)
            if dyn_mapper.is_valid:
                # Validate spatial continuity when an accepted transform exists
                if active_mapper is not None and active_mapper.is_valid:
                    p_old = active_mapper.pitch_to_pixel(52.5, 34.0)
                    p_new = dyn_mapper.pitch_to_pixel(52.5, 34.0)
                    if p_old[0] is not None and p_new[0] is not None:
                        jump_px = math.hypot(p_new[0] - p_old[0], p_new[1] - p_old[1])
                        if jump_px > 180.0:
                            logger.debug("Discontinuous homography shift at frame %d (jump=%.1fpx)", frame_idx, jump_px)

                active_mapper = dyn_mapper
                current_mapper = dyn_mapper
            elif calibration is not None:
                current_mapper = active_mapper
            else:
                current_mapper = None

        # --- Observations ──────────────────────────────────────────────────
        # Players
        if len(tracked) > 0 and tracked.tracker_id is not None:
            for i in range(len(tracked)):
                tid = int(tracked.tracker_id[i])
                cls_id = int(tracked.class_id[i])
                conf = float(tracked.confidence[i]) if tracked.confidence is not None else 0.0
                x1, y1, x2, y2 = tracked.xyxy[i].astype(float)
                team = team_assignments.get(tid, TeamLabel.unknown)
                obj_cls = _CLASS_ID_TO_OBJECT_CLASS.get(cls_id, ObjectClass.player)

                bbox_obj = BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2)
                anchor_x, anchor_y = compute_anchor(bbox_obj, obj_cls)

                if current_mapper and current_mapper.is_valid:
                    px_m, py_m, x_norm, y_norm, m_status = current_mapper.pixel_to_pitch(anchor_x, anchor_y)
                else:
                    px_m, py_m, x_norm, y_norm, m_status = None, None, None, None, MappingStatus.unmapped

                observations.append({
                    "frame_index": frame_idx,
                    "timestamp_seconds": round(ts, 4),
                    "track_id": tid,
                    "object_class": obj_cls.value,
                    "team": team.value,
                    "bbox": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
                    "confidence": round(conf, 4),
                    "footpoint_x": (x1 + x2) / 2,
                    "footpoint_y": y2,
                    "anchor_x": round(anchor_x, 2),
                    "anchor_y": round(anchor_y, 2),
                    "pitch_x": round(px_m, 2) if px_m is not None else None,
                    "pitch_y": round(py_m, 2) if py_m is not None else None,
                    "x_normalized": round(x_norm, 4) if x_norm is not None else None,
                    "y_normalized": round(y_norm, 4) if y_norm is not None else None,
                    "mapping_status": m_status.value,
                    "mapping_confidence": round(conf, 4) if m_status == MappingStatus.mapped else None,
                })

        # Ball (no track_id)
        if len(result.ball) > 0:
            ball_detected_frames += 1
            for i in range(len(result.ball)):
                conf = float(result.ball.confidence[i]) if result.ball.confidence is not None else 0.0
                x1, y1, x2, y2 = result.ball.xyxy[i].astype(float)
                bbox_obj = BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2)
                anchor_x, anchor_y = compute_anchor(bbox_obj, ObjectClass.ball)

                if current_mapper and current_mapper.is_valid:
                    px_m, py_m, x_norm, y_norm, m_status = current_mapper.pixel_to_pitch(anchor_x, anchor_y)
                else:
                    px_m, py_m, x_norm, y_norm, m_status = None, None, None, None, MappingStatus.unmapped

                observations.append({
                    "frame_index": frame_idx,
                    "timestamp_seconds": round(ts, 4),
                    "track_id": None,
                    "object_class": ObjectClass.ball.value,
                    "team": TeamLabel.unknown.value,
                    "bbox": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
                    "confidence": round(conf, 4),
                    "footpoint_x": (x1 + x2) / 2,
                    "footpoint_y": (y1 + y2) / 2,
                    "anchor_x": round(anchor_x, 2),
                    "anchor_y": round(anchor_y, 2),
                    "pitch_x": round(px_m, 2) if px_m is not None else None,
                    "pitch_y": round(py_m, 2) if py_m is not None else None,
                    "x_normalized": round(x_norm, 4) if x_norm is not None else None,
                    "y_normalized": round(y_norm, 4) if y_norm is not None else None,
                    "mapping_status": m_status.value,
                    "mapping_confidence": round(conf, 4) if m_status == MappingStatus.mapped else None,
                })

        # --- Annotate and write frame ───────────────────────────────────────
        annotated = _annotate_frame(
            frame, tracked, result.ball,
            team_assignments, trails, team_map,
            tracked.class_id if len(tracked) > 0 else np.array([]),
        )

        if frame_writer is None:
            frame_writer = create_video_writer(output_video_path, metadata.fps, out_w, out_h)

        frame_writer.write(annotated)

    # ── Finalise ──────────────────────────────────────────────────────────────
    if frame_writer is not None:
        frame_writer.release()
        ensure_browser_compatible_video(output_video_path)

    _progress(95, "saving_observations")
    observations_path.parent.mkdir(parents=True, exist_ok=True)
    with observations_path.open("w") as f:
        json.dump(observations, f, indent=None)

    elapsed = time.time() - start_time
    processing_fps = frames_processed / elapsed if elapsed > 0 else None

    # Mapping diagnostics
    mapped_count = sum(1 for o in observations if o.get("mapping_status") == MappingStatus.mapped.value)
    coverage = round(mapped_count / max(len(observations), 1), 4) if observations else None
    cal_status = "calibrated" if (active_mapper and active_mapper.is_valid) else "uncalibrated"
    reproj_err = round(active_mapper.reprojection_error, 2) if (active_mapper and active_mapper.reprojection_error is not None) else None

    summary = TrackingSummary(
        frames_processed=frames_processed,
        duration_seconds=metadata.duration_seconds,
        total_observations=len(observations),
        player_tracks=len(player_track_ids),
        ball_detected_frames=ball_detected_frames,
        team_a_player_count=team_counts[TeamLabel.team_a],
        team_b_player_count=team_counts[TeamLabel.team_b],
        unknown_team_count=team_counts[TeamLabel.unknown],
        processing_fps=round(processing_fps, 2) if processing_fps else None,
        calibration_status=cal_status,
        reprojection_error=reproj_err,
        mapped_observations_count=mapped_count,
        mapping_coverage=coverage,
    )

    _progress(100, "completed")
    logger.info(
        "Pipeline complete: %d frames in %.1fs (%.1f fps proc). "
        "Ball detected in %d frames. Tracks: %d. Mapped: %d/%d (%.1f%%).",
        frames_processed, elapsed, processing_fps or 0,
        mapped_count, len(observations), (coverage or 0.0) * 100.0,
    )
    return summary


