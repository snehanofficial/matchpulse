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
        return _registry.get(job_id)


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
