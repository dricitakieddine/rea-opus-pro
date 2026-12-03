"""Job queue and background processor for video processing pipeline.

Uses SQLite as the job store — no external dependencies (Redis, RabbitMQ, etc.)
needed for MVP. A background worker thread polls for pending jobs and processes
them sequentially.
"""

import enum
import logging
import os
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, Optional

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .. import crud
from ..config import settings
from ..database import Base, engine, SessionLocal

logger = logging.getLogger(__name__)


class JobType(str, enum.Enum):
    ANALYZE = "analyze"
    RENDER = "render"
    SEO = "seo"


class JobStatus(str, enum.Enum):
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


# In-memory job registry: job_id -> {"type": JobType, "status": JobStatus, ...}
_jobs: Dict[str, dict] = {}
_job_lock = threading.Lock()

# Worker thread
_worker_thread: Optional[threading.Thread] = None
_worker_stop = threading.Event()
_worker_started = False

# Job handlers: JobType -> callable
_job_handlers: Dict[JobType, Callable] = {}


def register_handler(job_type: JobType, handler: Callable) -> None:
    """Register a handler function for a job type."""
    _job_handlers[job_type] = handler


def _get_db() -> Session:
    return SessionLocal()


def enqueue_job(
    job_type: JobType,
    project_id: Optional[int] = None,
    clip_id: Optional[int] = None,
    payload: Optional[dict] = None,
) -> str:
    """Create a new job and add it to the queue. Returns the job ID."""
    job_id = str(uuid.uuid4())
    with _job_lock:
        _jobs[job_id] = {
            "id": job_id,
            "type": job_type,
            "status": JobStatus.QUEUED,
            "project_id": project_id,
            "clip_id": clip_id,
            "payload": payload or {},
            "created_at": datetime.utcnow(),
            "started_at": None,
            "completed_at": None,
            "error": None,
            "progress": 0.0,
            "current_step": None,
        }
    logger.info("Enqueued job %s (type=%s, project_id=%s, clip_id=%s)", job_id, job_type, project_id, clip_id)
    _ensure_worker_started()
    return job_id


def enqueue_analysis(project_id: int) -> str:
    return enqueue_job(JobType.ANALYZE, project_id=project_id)


def enqueue_render(
    clip_id: int,
    aspect_ratio: str = "9:16",
    reframe_enabled: bool = True,
    burn_captions: bool = True,
) -> str:
    return enqueue_job(
        JobType.RENDER,
        clip_id=clip_id,
        payload={
            "aspect_ratio": aspect_ratio,
            "reframe_enabled": reframe_enabled,
            "burn_captions": burn_captions,
        },
    )


def enqueue_seo(clip_id: int) -> str:
    return enqueue_job(JobType.SEO, clip_id=clip_id)


def get_job(job_id: str) -> Optional[dict]:
    with _job_lock:
        return _jobs.get(job_id)


def _ensure_worker_started() -> None:
    global _worker_started
    if not _worker_started:
        _worker_started = True
        _worker_stop.clear()
        _worker_thread = threading.Thread(target=_worker_loop, daemon=True, name="job-worker")
        _worker_thread.start()
        logger.info("Job worker thread started")


def _worker_loop() -> None:
    """Main worker loop: poll for queued jobs and process them."""
    logger.info("Job worker loop started")
    while not _worker_stop.is_set():
        job = _pop_next_job()
        if job is None:
            time.sleep(0.5)
            continue

        job_id = job["id"]
        job_type = job["type"]
        handler = _job_handlers.get(job_type)

        if handler is None:
            logger.error("No handler registered for job type %s", job_type)
            _fail_job(job_id, f"No handler for job type {job_type}")
            continue

        try:
            _mark_processing(job_id)
            handler(job)
            _mark_completed(job_id)
        except Exception as exc:  # pylint: disable=broad-except
            logger.exception("Job %s failed: %s", job_id, exc)
            _fail_job(job_id, str(exc))

    logger.info("Job worker loop stopped")


def _pop_next_job() -> Optional[dict]:
    with _job_lock:
        for job in _jobs.values():
            if job["status"] == JobStatus.QUEUED:
                return dict(job)  # shallow copy
        return None


def _mark_processing(job_id: str) -> None:
    with _job_lock:
        if job_id in _jobs:
            _jobs[job_id]["status"] = JobStatus.PROCESSING
            _jobs[job_id]["started_at"] = datetime.utcnow()


def _mark_completed(job_id: str) -> None:
    with _job_lock:
        if job_id in _jobs:
            _jobs[job_id]["status"] = JobStatus.COMPLETED
            _jobs[job_id]["completed_at"] = datetime.utcnow()
            _jobs[job_id]["progress"] = 100.0


def _fail_job(job_id: str, error: str) -> None:
    with _job_lock:
        if job_id in _jobs:
            _jobs[job_id]["status"] = JobStatus.FAILED
            _jobs[job_id]["error"] = error
            _jobs[job_id]["completed_at"] = datetime.utcnow()


def stop_worker() -> None:
    """Signal the worker to stop (for clean shutdown)."""
    _worker_stop.set()
    if _worker_thread and _worker_thread.is_alive():
        _worker_thread.join(timeout=5)


def update_job_progress(job_id: str, progress: float, current_step: Optional[str] = None) -> None:
    """Update a job's progress and current step."""
    with _job_lock:
        if job_id in _jobs:
            _jobs[job_id]["progress"] = max(0.0, min(100.0, progress))
            if current_step is not None:
                _jobs[job_id]["current_step"] = current_step