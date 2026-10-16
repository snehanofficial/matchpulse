"""
Job API routes:
  POST /api/jobs            — upload video, create and queue job
  GET  /api/jobs/{job_id}   — poll job status
  GET  /api/jobs/{job_id}/results — fetch results when complete
  GET  /api/jobs/{job_id}/video   — stream annotated video
  GET  /api/jobs/{job_id}/observations — download tracking JSON
"""
from __future__ import annotations

import json
import logging
import mimetypes
import uuid
from pathlib import Path
from typing import List, Optional

from anyio import to_thread
from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from app.core.config import settings
from app.schemas.events import (
    AttackTransitionEvent,
    ControlEstimate,
    EventDetectionConfig,
    EventDetectionSummary,
)
from app.schemas.replays import (
    ReplayDeleteResponse,
    ReplayGenerateRequest,
    ReplayListResponse,
    ReplayMetadata,
    ReplayStatus,
)
from app.schemas.spatial import MatchContextConfig, SpatialAnalyticsResult
from app.schemas.tracking import (
    JobCreateResponse,
    JobResultResponse,
    JobStatus,
    JobStatusResponse,
    TrackingSummary,
)
from app.services import job_registry
from app.services.control_estimator import ControlEstimator
from app.services.event_aggregator import EventAggregator
from app.services.spatial_analytics import SpatialAnalyticsEngine
from app.services.tracking_pipeline import run_pipeline
from app.services.replay_service import ReplayService, _sanitize_id
from app.services.transition_detector import TransitionDetector
from app.services.video_io import VideoValidationError, validate_and_get_metadata

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/jobs", tags=["jobs"])

# ── Helpers ───────────────────────────────────────────────────────────────────

def _safe_filename(original: str) -> str:
    """Generate a server-side filename that is safe and unique."""
    suffix = Path(original).suffix.lower()
    return f"{uuid.uuid4().hex}{suffix}"


def _assert_allowed_extension(filename: str) -> None:
    suffix = Path(filename).suffix.lower()
    if suffix not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type '{suffix}'. "
                   f"Allowed: {sorted(settings.ALLOWED_EXTENSIONS)}",
        )


def _resolve_output_path(job_id: str, filename: str) -> Path:
    """
    Resolve an output file path inside OUTPUT_DIR.
    Guards against path traversal by checking the resolved path.
    """
    base = settings.OUTPUT_DIR.resolve()
    target = (base / job_id / filename).resolve()
    if not str(target).startswith(str(base)):
        raise HTTPException(status_code=400, detail="Invalid path.")
    return target


# ── Background processing ─────────────────────────────────────────────────────

def _run_job_background(
    job_id: str,
    upload_path: Path,
    calibration_path: Optional[Path] = None,
    match_context: Optional[MatchContextConfig] = None,
) -> None:
    """Called in a background thread via FastAPI BackgroundTasks."""
    import cv2
    from app.schemas.tracking import JobStatus
    from app.services.pitch_mapper import draw_pitch_diagram

    record = job_registry.get_job(job_id)
    if record is None:
        return

    job_registry.set_status(job_id, JobStatus.processing)
    record.status = JobStatus.processing

    output_dir = settings.OUTPUT_DIR / job_id
    output_dir.mkdir(parents=True, exist_ok=True)
    output_video = output_dir / "annotated.mp4"
    observations_file = output_dir / "observations.json"
    spatial_file = output_dir / "spatial_analytics.json"
    context_file = output_dir / "match_context.json"

    def _cb(pct: int, stage: str) -> None:
        job_registry.update_job(job_id, progress=pct, stage=stage)

    try:
        summary = run_pipeline(
            video_path=upload_path,
            output_video_path=output_video,
            observations_path=observations_file,
            job=record,
            progress_cb=_cb,
            calibration=calibration_path,
        )

        # Generate diagnostic 2D pitch diagram and spatial analytics
        if observations_file.exists():
            try:
                obs_data = json.loads(observations_file.read_text(encoding="utf-8"))
                diagram = draw_pitch_diagram(obs_data)
                cv2.imwrite(str(output_dir / "pitch_diagram.png"), diagram)

                # Run Spatial Analytics
                ctx = match_context or MatchContextConfig()
                engine = SpatialAnalyticsEngine(context=ctx)
                spatial_result = engine.analyze(
                    obs_data,
                    job_id=job_id,
                    calibration_status=summary.calibration_status or "calibrated",
                    reprojection_error=summary.reprojection_error,
                )
                spatial_file.write_text(spatial_result.model_dump_json(indent=2), encoding="utf-8")
                context_file.write_text(ctx.model_dump_json(indent=2), encoding="utf-8")

                # Run Attack Transition Detection (Phase 4)
                ctrl_estimator = ControlEstimator()
                ctrl_estimates = ctrl_estimator.estimate_sequence(obs_data)
                trans_detector = TransitionDetector(context=ctx)
                raw_events = trans_detector.detect_all(obs_data, ctrl_estimates)
                aggregator = EventAggregator()
                events_summary = aggregator.aggregate_and_deduplicate(
                    raw_events,
                    job_id=job_id,
                    total_frames=summary.frames_processed,
                    observations=obs_data,
                )
                events_file = output_dir / "attack_transitions.json"
                control_file = output_dir / "control_estimates.json"
                events_file.write_text(events_summary.model_dump_json(indent=2), encoding="utf-8")
                control_file.write_text(json.dumps([c.model_dump() for c in ctrl_estimates], indent=2), encoding="utf-8")
            except Exception as e:
                logger.warning("Could not generate pitch diagram / spatial / events for job %s: %s", job_id, e)

        events_file = output_dir / "attack_transitions.json"
        job_registry.update_job(
            job_id,
            status=JobStatus.completed,
            stage="completed",
            progress=100,
            output_video_path=str(output_video),
            observations_path=str(observations_file),
            spatial_analytics_path=str(spatial_file) if spatial_file.exists() else None,
            events_path=str(events_file) if events_file.exists() else None,
            match_context=match_context,
        )
        logger.info("Job %s completed: %s", job_id, summary)
    except Exception as exc:
        logger.exception("Job %s failed: %s", job_id, exc)
        job_registry.update_job(
            job_id,
            status=JobStatus.failed,
            stage="failed",
            error=str(exc),
        )


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("", response_model=JobCreateResponse, status_code=202)
async def create_job(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    calibration_file: Optional[UploadFile] = None,
    match_context: Optional[str] = Form(None),
) -> JobCreateResponse:
    """
    Accept a video upload, optional calibration JSON, optional match context JSON, validate, persist, and start processing.
    """

    settings.ensure_dirs()

    if file.filename is None:
        raise HTTPException(status_code=400, detail="Filename missing.")

    _assert_allowed_extension(file.filename)

    # Validate match context early if provided
    context_obj: Optional[MatchContextConfig] = None
    if match_context:
        try:
            context_obj = MatchContextConfig.model_validate_json(match_context)
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Invalid match_context configuration: {e}")

    safe_name = _safe_filename(file.filename)
    upload_path = settings.UPLOAD_DIR / safe_name

    # Stream to disk — avoid loading the whole file into memory
    chunk_size = 1024 * 1024  # 1 MB
    written = 0
    too_large = False
    with upload_path.open("wb") as fp:
        while True:
            chunk = await file.read(chunk_size)
            if not chunk:
                break
            written += len(chunk)
            if written > settings.MAX_UPLOAD_BYTES:
                too_large = True
                break
            fp.write(chunk)

    if too_large:
        upload_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size "
                   f"({settings.MAX_UPLOAD_BYTES // 1_000_000} MB).",
        )

    # Validate the file is a real, readable video (not just a renamed extension)
    try:
        # Run blocking I/O in a thread to avoid blocking the event loop
        await to_thread.run_sync(lambda: validate_and_get_metadata(upload_path))
    except VideoValidationError as exc:
        upload_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc))

    record = job_registry.create_job()
    job_registry.update_job(record.job_id, upload_path=str(upload_path), match_context=context_obj)

    cal_path: Optional[Path] = None
    if calibration_file is not None and calibration_file.filename:
        try:
            cal_bytes = await calibration_file.read()
            json.loads(cal_bytes.decode("utf-8"))
            cal_path = settings.UPLOAD_DIR / f"{record.job_id}_calibration.json"
            cal_path.write_bytes(cal_bytes)
        except Exception as e:
            upload_path.unlink(missing_ok=True)
            raise HTTPException(status_code=422, detail=f"Invalid calibration JSON file: {e}")

    # Start background thread (not async — this is CPU/GPU intensive blocking work)
    background_tasks.add_task(_run_job_background, record.job_id, upload_path, cal_path, context_obj)

    return JobCreateResponse(job_id=record.job_id, status=JobStatus.queued)



@router.get("/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str) -> JobStatusResponse:
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return JobStatusResponse(
        job_id=record.job_id,
        status=record.status,
        progress=record.progress,
        stage=record.stage,
        error=record.error,
    )


@router.get("/{job_id}/results", response_model=JobResultResponse)
async def get_job_results(job_id: str) -> JobResultResponse:
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if record.status != JobStatus.completed:
        raise HTTPException(
            status_code=409,
            detail=f"Job is {record.status.value}, not completed.",
        )

    # Load observations to build summary
    summary = None
    metadata = None
    if record.observations_path:
        obs_path = Path(record.observations_path)
        if obs_path.exists():
            with obs_path.open() as f:
                obs = json.load(f)

            frames = sorted({o["frame_index"] for o in obs})
            player_tracks = {
                o["track_id"] for o in obs
                if o["track_id"] is not None
            }
            ball_frames = {
                o["frame_index"] for o in obs
                if o["object_class"] == "ball"
            }
            team_a = sum(1 for o in obs if o["team"] == "team_a" and o["track_id"] is not None)
            team_b = sum(1 for o in obs if o["team"] == "team_b" and o["track_id"] is not None)
            unknown = sum(1 for o in obs if o["team"] == "unknown" and o["track_id"] is not None)

            mapped_count = sum(1 for o in obs if o.get("mapping_status") == "mapped")
            coverage = round(mapped_count / max(len(obs), 1), 4) if obs else None

            max_ts = max((o["timestamp_seconds"] for o in obs), default=None)
            summary = TrackingSummary(
                frames_processed=len(frames),
                duration_seconds=max_ts,
                total_observations=len(obs),
                player_tracks=len(player_tracks),
                ball_detected_frames=len(ball_frames),
                team_a_player_count=team_a,
                team_b_player_count=team_b,
                unknown_team_count=unknown,
                mapped_observations_count=mapped_count,
                mapping_coverage=coverage,
            )

    if record.upload_path:
        try:
            from app.services.video_io import validate_and_get_metadata
            meta = await to_thread.run_sync(
                lambda: validate_and_get_metadata(Path(record.upload_path))
            )
            metadata = meta
        except Exception:
            pass

    video_url = f"/api/jobs/{job_id}/video" if record.output_video_path else None
    obs_url = f"/api/jobs/{job_id}/observations" if record.observations_path else None
    pitch_diagram_url = f"/api/jobs/{job_id}/pitch-diagram" if (settings.OUTPUT_DIR / job_id / "pitch_diagram.png").exists() else None
    spatial_analytics_url = f"/api/jobs/{job_id}/spatial-analytics" if record.observations_path else None

    # Load or compute spatial analytics
    spatial_analytics = None
    output_dir = settings.OUTPUT_DIR / job_id
    analytics_file = output_dir / "spatial_analytics.json"
    if analytics_file.exists():
        try:
            spatial_analytics = SpatialAnalyticsResult.model_validate_json(analytics_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    elif record.observations_path and Path(record.observations_path).exists():
        try:
            obs_data = json.loads(Path(record.observations_path).read_text(encoding="utf-8"))
            ctx = record.match_context if isinstance(record.match_context, MatchContextConfig) else (
                MatchContextConfig.model_validate(record.match_context) if record.match_context else MatchContextConfig()
            )
            engine = SpatialAnalyticsEngine(context=ctx)
            spatial_analytics = engine.analyze(obs_data, job_id=job_id)
            analytics_file.write_text(spatial_analytics.model_dump_json(indent=2), encoding="utf-8")
        except Exception as e:
            logger.warning("Could not compute spatial analytics for results %s: %s", job_id, e)

    # Load or compute events summary (Phase 4)
    events_url = f"/api/jobs/{job_id}/events" if record.observations_path else None
    events_summary = None
    if record.observations_path:
        try:
            events_summary = _get_or_compute_events(job_id, record)
        except Exception as e:
            logger.warning("Could not compute events summary for results %s: %s", job_id, e)

    return JobResultResponse(
        job_id=job_id,
        video_url=video_url,
        observations_url=obs_url,
        pitch_diagram_url=pitch_diagram_url,
        spatial_analytics_url=spatial_analytics_url,
        events_url=events_url,
        summary=summary,
        metadata=metadata,
        match_context=record.match_context or MatchContextConfig(),
        spatial_analytics=spatial_analytics,
        events_summary=events_summary,
    )


@router.get("/{job_id}/video")
async def get_annotated_video(job_id: str):
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if record.status != JobStatus.completed or not record.output_video_path:
        raise HTTPException(status_code=409, detail="Video not ready.")

    video_path = Path(record.output_video_path)
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Output video missing.")

    # Guard against path traversal
    base = settings.OUTPUT_DIR.resolve()
    if not str(video_path.resolve()).startswith(str(base)):
        raise HTTPException(status_code=403, detail="Forbidden.")

    return FileResponse(
        path=str(video_path),
        media_type="video/mp4",
        filename="annotated.mp4",
        content_disposition_type="inline",
    )


@router.get("/{job_id}/observations")
async def get_observations(job_id: str):
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if record.status != JobStatus.completed or not record.observations_path:
        raise HTTPException(status_code=409, detail="Observations not ready.")

    obs_path = Path(record.observations_path)
    if not obs_path.exists():
        raise HTTPException(status_code=404, detail="Observations file missing.")

    base = settings.OUTPUT_DIR.resolve()
    if not str(obs_path.resolve()).startswith(str(base)):
        raise HTTPException(status_code=403, detail="Forbidden.")

    return FileResponse(
        path=str(obs_path),
        media_type="application/json",
        filename="observations.json",
    )


@router.get("/{job_id}/pitch-diagram")
async def get_pitch_diagram(
    job_id: str,
    frame_index: Optional[int] = None,
    timestamp: Optional[float] = None,
    show_trails: bool = False,
    trail_seconds: float = 2.0,
    draw_mode: str = "current",
):
    import cv2
    from fastapi import Response
    from app.services.pitch_mapper import draw_pitch_diagram

    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if record.status != JobStatus.completed:
        raise HTTPException(status_code=409, detail="Job not completed.")

    output_dir = settings.OUTPUT_DIR / job_id
    obs_file = output_dir / "observations.json"

    # If dynamic query parameters were provided and observations exist, render on the fly
    if (frame_index is not None or timestamp is not None or show_trails or draw_mode != "current") and obs_file.exists():
        try:
            obs_data = json.loads(obs_file.read_text(encoding="utf-8"))
            diagram = draw_pitch_diagram(
                obs_data,
                selected_frame=frame_index,
                selected_timestamp=timestamp,
                show_trails=show_trails,
                trail_seconds=trail_seconds,
                draw_mode=draw_mode,
            )
            ret, buf = cv2.imencode(".png", diagram)
            if ret:
                return Response(content=buf.tobytes(), media_type="image/png")
        except Exception as e:
            logger.warning("Dynamic pitch diagram rendering error: %s", e)

    diagram_path = output_dir / "pitch_diagram.png"
    if not diagram_path.exists():
        if obs_file.exists():
            obs_data = json.loads(obs_file.read_text(encoding="utf-8"))
            diagram = draw_pitch_diagram(obs_data)
            cv2.imwrite(str(diagram_path), diagram)
        else:
            raise HTTPException(status_code=404, detail="Pitch diagram not available.")

    base = settings.OUTPUT_DIR.resolve()
    if not str(diagram_path.resolve()).startswith(str(base)):
        raise HTTPException(status_code=403, detail="Forbidden.")

    return FileResponse(
        path=str(diagram_path),
        media_type="image/png",
        filename="pitch_diagram.png",
    )


@router.get("/{job_id}/context", response_model=MatchContextConfig)
async def get_match_context(job_id: str) -> MatchContextConfig:
    """Retrieve the configured match context (team directions, thresholds) for a job."""
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if record.match_context is not None:
        if isinstance(record.match_context, MatchContextConfig):
            return record.match_context
        elif isinstance(record.match_context, dict):
            return MatchContextConfig.model_validate(record.match_context)
    return MatchContextConfig()


def _get_or_compute_events(
    job_id: str,
    record: JobRecord,
    context: Optional[MatchContextConfig] = None,
    force_recompute: bool = False,
) -> EventDetectionSummary:
    output_dir = settings.OUTPUT_DIR / job_id
    output_dir.mkdir(parents=True, exist_ok=True)
    events_file = output_dir / "attack_transitions.json"
    control_file = output_dir / "control_estimates.json"

    if not force_recompute and events_file.exists():
        try:
            return EventDetectionSummary.model_validate_json(events_file.read_text(encoding="utf-8"))
        except Exception:
            pass

    if not record.observations_path:
        raise HTTPException(status_code=404, detail="Observations path missing.")

    obs_path = Path(record.observations_path)
    if not obs_path.exists():
        raise HTTPException(status_code=404, detail="Observations file missing.")

    obs_data = json.loads(obs_path.read_text(encoding="utf-8"))
    ctx = context or (
        record.match_context if isinstance(record.match_context, MatchContextConfig)
        else (MatchContextConfig.model_validate(record.match_context) if record.match_context else MatchContextConfig())
    )

    ctrl_estimator = ControlEstimator()
    ctrl_estimates = ctrl_estimator.estimate_sequence(obs_data)
    trans_detector = TransitionDetector(context=ctx)
    raw_events = trans_detector.detect_all(obs_data, ctrl_estimates)
    aggregator = EventAggregator()
    frames_count = len({o.get("frame_index", 0) for o in obs_data})
    events_summary = aggregator.aggregate_and_deduplicate(
        raw_events,
        job_id=job_id,
        total_frames=frames_count,
        observations=obs_data,
    )

    events_file.write_text(events_summary.model_dump_json(indent=2), encoding="utf-8")
    control_file.write_text(json.dumps([c.model_dump() for c in ctrl_estimates], indent=2), encoding="utf-8")

    job_registry.update_job(job_id, events_path=str(events_file))
    return events_summary


def _get_or_compute_control(job_id: str, record: JobRecord) -> List[ControlEstimate]:
    output_dir = settings.OUTPUT_DIR / job_id
    output_dir.mkdir(parents=True, exist_ok=True)
    control_file = output_dir / "control_estimates.json"
    if control_file.exists():
        try:
            raw = json.loads(control_file.read_text(encoding="utf-8"))
            return [ControlEstimate.model_validate(c) for c in raw]
        except Exception:
            pass

    if not record.observations_path or not Path(record.observations_path).exists():
        raise HTTPException(status_code=404, detail="Observations file missing.")

    obs_data = json.loads(Path(record.observations_path).read_text(encoding="utf-8"))
    ctrl_estimator = ControlEstimator()
    ctrl_estimates = ctrl_estimator.estimate_sequence(obs_data)
    control_file.write_text(json.dumps([c.model_dump() for c in ctrl_estimates], indent=2), encoding="utf-8")
    return ctrl_estimates


@router.put("/{job_id}/context", response_model=SpatialAnalyticsResult)
async def update_match_context(
    job_id: str,
    context: MatchContextConfig,
) -> SpatialAnalyticsResult:
    """
    Update match context for a completed job and immediately recalculate spatial analytics
    and attack transition candidates.
    """
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if record.status != JobStatus.completed or not record.observations_path:
        raise HTTPException(status_code=409, detail="Job must be completed before configuring match context.")

    obs_path = Path(record.observations_path)
    if not obs_path.exists():
        raise HTTPException(status_code=404, detail="Observations file missing.")

    obs_data = json.loads(obs_path.read_text(encoding="utf-8"))
    engine = SpatialAnalyticsEngine(context=context)

    output_dir = settings.OUTPUT_DIR / job_id
    output_dir.mkdir(parents=True, exist_ok=True)
    spatial_result = engine.analyze(obs_data, job_id=job_id)

    (output_dir / "match_context.json").write_text(context.model_dump_json(indent=2), encoding="utf-8")
    (output_dir / "spatial_analytics.json").write_text(spatial_result.model_dump_json(indent=2), encoding="utf-8")

    # Recompute attack transitions with updated context
    try:
        _get_or_compute_events(job_id, record, context=context, force_recompute=True)
    except Exception as e:
        logger.warning("Could not recompute events on context update for %s: %s", job_id, e)

    job_registry.update_job(
        job_id,
        match_context=context,
        spatial_analytics_path=str(output_dir / "spatial_analytics.json"),
    )
    return spatial_result


@router.get("/{job_id}/spatial-analytics", response_model=SpatialAnalyticsResult)
async def get_spatial_analytics(job_id: str) -> SpatialAnalyticsResult:
    """
    Retrieve spatial analytics metrics for a completed job.
    """
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if record.status != JobStatus.completed or not record.observations_path:
        raise HTTPException(status_code=409, detail=f"Job is {record.status.value}, not completed.")

    output_dir = settings.OUTPUT_DIR / job_id
    analytics_file = output_dir / "spatial_analytics.json"
    if analytics_file.exists():
        try:
            return SpatialAnalyticsResult.model_validate_json(analytics_file.read_text(encoding="utf-8"))
        except Exception:
            pass

    obs_path = Path(record.observations_path)
    if not obs_path.exists():
        raise HTTPException(status_code=404, detail="Observations file missing.")

    obs_data = json.loads(obs_path.read_text(encoding="utf-8"))
    ctx = record.match_context if isinstance(record.match_context, MatchContextConfig) else (
        MatchContextConfig.model_validate(record.match_context) if record.match_context else MatchContextConfig()
    )
    engine = SpatialAnalyticsEngine(context=ctx)
    res = engine.analyze(obs_data, job_id=job_id)
    analytics_file.write_text(res.model_dump_json(indent=2), encoding="utf-8")
    return res


# ── Phase 4: Attack Transition Finder Endpoints ──────────────────────────────

@router.get("/{job_id}/events/summary", response_model=EventDetectionSummary)
async def get_events_summary_endpoint(job_id: str) -> EventDetectionSummary:
    """
    Retrieve aggregate candidate attack transition summary for a completed job.
    """
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if record.status != JobStatus.completed or not record.observations_path:
        raise HTTPException(status_code=409, detail=f"Job is {record.status.value}, not completed.")

    return _get_or_compute_events(job_id, record)


@router.get("/{job_id}/events", response_model=List[AttackTransitionEvent])
async def list_events_endpoint(
    job_id: str,
    event_type: Optional[str] = Query(None, description="Filter by event type"),
    team: Optional[str] = Query(None, description="Filter by team ('team_a', 'team_b', 'unknown')"),
    confidence: Optional[str] = Query(None, description="Filter by confidence level ('low', 'medium', 'high')"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> List[AttackTransitionEvent]:
    """
    List candidate attack transition events with optional filtering and pagination.
    """
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if record.status != JobStatus.completed or not record.observations_path:
        raise HTTPException(status_code=409, detail=f"Job is {record.status.value}, not completed.")

    summary = _get_or_compute_events(job_id, record)
    events = summary.events

    if event_type:
        events = [e for e in events if e.event_type.value == event_type]
    if team:
        events = [e for e in events if e.team == team]
    if confidence:
        events = [e for e in events if e.confidence_level.value == confidence]

    return events[offset : offset + limit]


@router.get("/{job_id}/events/{event_id}", response_model=AttackTransitionEvent)
async def get_event_detail_endpoint(job_id: str, event_id: str) -> AttackTransitionEvent:
    """
    Retrieve full details and supporting evidence for a single candidate transition event.
    """
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if record.status != JobStatus.completed or not record.observations_path:
        raise HTTPException(status_code=409, detail=f"Job is {record.status.value}, not completed.")

    summary = _get_or_compute_events(job_id, record)
    for e in summary.events:
        if e.event_id == event_id:
            return e

    raise HTTPException(status_code=404, detail=f"Event '{event_id}' not found in job '{job_id}'.")


@router.get("/{job_id}/control", response_model=List[ControlEstimate])
async def get_control_estimates_endpoint(job_id: str) -> List[ControlEstimate]:
    """
    Retrieve frame-by-frame team control estimates for diagnostic review.
    """
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if record.status != JobStatus.completed or not record.observations_path:
        raise HTTPException(status_code=409, detail=f"Job is {record.status.value}, not completed.")

    return _get_or_compute_control(job_id, record)


# ── Replay Generation & Export Endpoints (Phase 5) ────────────────────────────

def _process_replays_background(job_id: str, replay_ids: List[str]) -> None:
    """Execute replay video extraction in background thread."""
    service = ReplayService()
    for rid in replay_ids:
        try:
            service.extract_clip(job_id, rid)
        except Exception as exc:
            logger.exception("Background replay extraction failed for %s / %s: %s", job_id, rid, exc)


@router.post("/{job_id}/replays", response_model=ReplayListResponse)
async def generate_replays_endpoint(
    job_id: str,
    request: ReplayGenerateRequest,
    background_tasks: BackgroundTasks,
) -> ReplayListResponse:
    """
    Generate subclip replays for selected candidate transition events.
    Supports configurable pre-roll, post-roll, and tactical 2D pitch radar overlay.
    """
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    if record.status != JobStatus.completed or not record.observations_path:
        raise HTTPException(status_code=409, detail=f"Job is {record.status.value}, not completed.")

    service = ReplayService()
    try:
        events = service.load_events(job_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    event_map = {e.event_id: e for e in events}
    for eid in request.event_ids:
        if eid not in event_map:
            raise HTTPException(status_code=400, detail=f"Event ID '{eid}' not found in job '{job_id}'.")

    try:
        source_path = service.find_source_video(job_id)
        source_meta = validate_and_get_metadata(source_path)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Cannot read source video for job '{job_id}': {exc}")

    existing_replays = service.load_replays_manifest(job_id)
    existing_by_id = {r.replay_id: r for r in existing_replays}

    newly_queued_ids: List[str] = []
    result_replays: List[ReplayMetadata] = []

    for eid in request.event_ids:
        ev = event_map[eid]
        prep = service.prepare_replay_entry(
            job_id=job_id,
            event=ev,
            source_meta=source_meta,
            pre_roll_seconds=request.pre_roll_seconds,
            post_roll_seconds=request.post_roll_seconds,
            include_radar=request.include_radar,
        )

        # Prevent duplicate concurrent/identical generation
        if prep.replay_id in existing_by_id:
            curr = existing_by_id[prep.replay_id]
            if curr.status in (ReplayStatus.completed, ReplayStatus.processing, ReplayStatus.queued):
                result_replays.append(curr)
                continue

        existing_by_id[prep.replay_id] = prep
        newly_queued_ids.append(prep.replay_id)
        result_replays.append(prep)

    service.save_replays_manifest(job_id, list(existing_by_id.values()))

    if newly_queued_ids:
        background_tasks.add_task(_process_replays_background, job_id, newly_queued_ids)

    return ReplayListResponse(
        job_id=job_id,
        total_replays=len(result_replays),
        replays=result_replays,
    )


@router.get("/{job_id}/replays", response_model=ReplayListResponse)
async def list_replays_endpoint(
    job_id: str,
    status: Optional[str] = Query(None, description="Filter by status: queued, processing, completed, failed"),
    event_id: Optional[str] = Query(None, description="Filter by event_id"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> ReplayListResponse:
    """
    List generated replays and processing statuses for a job.
    """
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

    service = ReplayService()
    replays = service.load_replays_manifest(job_id)

    if status:
        replays = [r for r in replays if r.status.value == status]
    if event_id:
        replays = [r for r in replays if r.event_id == event_id]

    total = len(replays)
    paged = replays[offset : offset + limit]

    return ReplayListResponse(
        job_id=job_id,
        total_replays=total,
        replays=paged,
    )


@router.get("/{job_id}/replays/{replay_id}", response_model=ReplayMetadata)
async def get_replay_detail_endpoint(job_id: str, replay_id: str) -> ReplayMetadata:
    """
    Retrieve metadata, boundaries, radar status, and errors for a specific replay.
    """
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

    service = ReplayService()
    replays = service.load_replays_manifest(job_id)
    for r in replays:
        if r.replay_id == replay_id:
            return r

    raise HTTPException(status_code=404, detail=f"Replay '{replay_id}' not found for job '{job_id}'.")


@router.get("/{job_id}/replays/{replay_id}/video")
async def get_replay_video_endpoint(job_id: str, replay_id: str) -> FileResponse:
    """
    Serve replay MP4 video inline for browser playback.
    """
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

    service = ReplayService()
    replay_dir = service.get_replay_dir(job_id)
    safe_replay = _sanitize_id(replay_id)
    video_path = (replay_dir / f"{safe_replay}.mp4").resolve()

    if not str(video_path).startswith(str(service.output_base)):
        raise HTTPException(status_code=400, detail="Invalid replay path.")
    if not video_path.exists() or video_path.stat().st_size == 0:
        raise HTTPException(status_code=404, detail=f"Replay video '{replay_id}.mp4' not found or empty.")

    return FileResponse(
        str(video_path),
        media_type="video/mp4",
        headers={
            "Content-Disposition": f'inline; filename="{safe_replay}.mp4"',
            "Accept-Ranges": "bytes",
        },
    )


@router.get("/{job_id}/replays/{replay_id}/download")
async def download_replay_endpoint(job_id: str, replay_id: str) -> FileResponse:
    """
    Download replay MP4 video with attachment disposition.
    """
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

    service = ReplayService()
    replays = service.load_replays_manifest(job_id)
    rep = next((r for r in replays if r.replay_id == replay_id), None)
    if rep is None:
        raise HTTPException(status_code=404, detail=f"Replay '{replay_id}' not found.")

    replay_dir = service.get_replay_dir(job_id)
    safe_replay = _sanitize_id(replay_id)
    video_path = (replay_dir / f"{safe_replay}.mp4").resolve()

    if not str(video_path).startswith(str(service.output_base)):
        raise HTTPException(status_code=400, detail="Invalid replay path.")
    if not video_path.exists() or video_path.stat().st_size == 0:
        raise HTTPException(status_code=404, detail=f"Replay video '{replay_id}.mp4' not found or empty.")

    filename = f"{job_id[:8]}_{rep.event_id}_{rep.team}_replay.mp4"
    return FileResponse(
        str(video_path),
        media_type="video/mp4",
        filename=filename,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.delete("/{job_id}/replays/{replay_id}", response_model=ReplayDeleteResponse)
async def delete_replay_endpoint(job_id: str, replay_id: str) -> ReplayDeleteResponse:
    """
    Delete a generated replay clip and its persisted manifest record.
    """
    record = job_registry.get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

    service = ReplayService()
    deleted = service.delete_replay(job_id, replay_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Replay '{replay_id}' not found for job '{job_id}'.")

    return ReplayDeleteResponse(status="deleted", replay_id=replay_id)



