"""Celery worker for background rendering tasks.

For production use with Redis. The FastAPI app also supports asyncio background 
tasks for development without Celery/Redis.
"""

from __future__ import annotations

import asyncio
import logging

from celery import Celery

from api.config import settings

logger = logging.getLogger(__name__)

# ── Celery App ─────────────────────────────────────────────────────────────────

celery_app = Celery(
    "animator",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=600,  # 10-minute hard limit
    task_soft_time_limit=540,  # 9-minute soft limit
    worker_prefetch_multiplier=1,  # One task at a time per worker
    worker_concurrency=2,  # 2 concurrent render workers
)


@celery_app.task(bind=True, name="animator.generate")
def generate_task(self, job_id: str) -> dict:
    """Celery task that runs the generation pipeline.

    This is the production-grade alternative to asyncio background tasks.
    Use this when deploying with separate Celery workers.
    """
    from api.job_store import JobStore
    from core.pipeline import Pipeline

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        store = JobStore()
        pipeline = Pipeline()

        job = loop.run_until_complete(store.get(job_id))
        if not job:
            logger.error(f"Job {job_id} not found")
            return {"error": "Job not found"}

        async def on_update(updated_job):
            await store.save(updated_job)

        result = loop.run_until_complete(pipeline.run(job, on_update=on_update))
        loop.run_until_complete(store.save(result))

        return {
            "job_id": result.job_id,
            "status": result.status.value,
            "output_path": result.output_path,
        }

    except Exception as e:
        logger.error(f"Celery task failed for job {job_id}: {e}", exc_info=True)
        return {"error": str(e)}
    finally:
        loop.close()


@celery_app.task(name="animator.cleanup")
def cleanup_old_files() -> dict:
    """Periodic task to clean up old rendered videos."""
    import time
    from pathlib import Path

    output_dir = settings.output_dir
    if not output_dir.exists():
        return {"deleted": 0}

    max_age_seconds = settings.video_retention_hours * 3600
    now = time.time()
    deleted = 0

    for f in output_dir.iterdir():
        if f.is_file() and f.suffix in {".mp4", ".wav", ".mp3"}:
            age = now - f.stat().st_mtime
            if age > max_age_seconds:
                f.unlink()
                deleted += 1
                logger.info(f"Cleaned up old file: {f.name}")

    return {"deleted": deleted}


# ── Celery Beat Schedule (periodic tasks) ──────────────────────────────────────

celery_app.conf.beat_schedule = {
    "cleanup-old-files": {
        "task": "animator.cleanup",
        "schedule": 3600.0,  # Every hour
    },
}
