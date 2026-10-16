"""
In-memory job registry — adequate for a single-process hackathon MVP.
No database, Redis, or external queue required.

Thread-safety: a lock protects the registry dict.
"""
from __future__ import annotations

import threading
from typing import Dict, Optional

from app.schemas.tracking import JobRecord, JobStatus

_registry: Dict[str, JobRecord] = {}
_lock = threading.Lock()


def create_job() -> JobRecord:
    record = JobRecord()
    with _lock:
        _registry[record.job_id] = record
    return record


def get_job(job_id: str) -> Optional[JobRecord]:
    with _lock:
        if job_id in _registry:
            return _registry[job_id]

        from app.core.config import settings
        out_dir = settings.OUTPUT_DIR / job_id
        if out_dir.is_dir() and (out_dir / "observations.json").exists():
            context = None
            ctx_file = out_dir / "match_context.json"
            if ctx_file.exists():
                try:
                    from app.schemas.spatial import MatchContextConfig
                    context = MatchContextConfig.model_validate_json(ctx_file.read_text(encoding="utf-8"))
                except Exception:
                    pass

            record = JobRecord(
                job_id=job_id,
                status=JobStatus.completed,
                progress=100,
                stage="completed",
                output_video_path=str(out_dir / "annotated.mp4") if (out_dir / "annotated.mp4").exists() else None,
                observations_path=str(out_dir / "observations.json"),
                spatial_analytics_path=str(out_dir / "spatial_analytics.json") if (out_dir / "spatial_analytics.json").exists() else None,
                events_path=str(out_dir / "attack_transitions.json") if (out_dir / "attack_transitions.json").exists() else None,
                match_context=context,
            )
            _registry[job_id] = record
            return record

        return None


def update_job(job_id: str, **kwargs) -> None:
    with _lock:
        record = _registry.get(job_id)
        if record is None:
            return
        for key, value in kwargs.items():
            setattr(record, key, value)


def set_status(job_id: str, status: JobStatus, error: Optional[str] = None) -> None:
    with _lock:
        record = _registry.get(job_id)
        if record is None:
            return
        record.status = status
        if error is not None:
            record.error = error
