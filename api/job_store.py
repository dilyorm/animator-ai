"""Job store — Redis-backed persistence for job states."""

from __future__ import annotations

import json
import logging
from datetime import datetime

import redis

from api.config import settings
from api.models import JobState

logger = logging.getLogger(__name__)


class JobStore:
    """Redis-backed store for job states."""

    def __init__(self, redis_url: str | None = None):
        self.redis_url = redis_url or settings.redis_url
        self._redis: redis.Redis | None = None
        self._prefix = "animator:job:"
        self._ttl = settings.video_retention_hours * 3600

    @property
    def client(self) -> redis.Redis:
        if self._redis is None:
            self._redis = redis.from_url(self.redis_url, decode_responses=True)
        return self._redis

    async def save(self, job: JobState) -> None:
        """Save a job state to Redis."""
        key = f"{self._prefix}{job.job_id}"
        data = job.model_dump_json()
        self.client.setex(key, self._ttl, data)
        logger.debug(f"Saved job {job.job_id} (status={job.status.value})")

    async def get(self, job_id: str) -> JobState | None:
        """Retrieve a job state from Redis."""
        key = f"{self._prefix}{job_id}"
        data = self.client.get(key)
        if data is None:
            return None
        try:
            return JobState.model_validate_json(data)
        except Exception as e:
            logger.error(f"Failed to parse job {job_id}: {e}")
            return None

    async def delete(self, job_id: str) -> None:
        """Delete a job from Redis."""
        key = f"{self._prefix}{job_id}"
        self.client.delete(key)

    async def list_jobs(self, limit: int = 50) -> list[JobState]:
        """List recent jobs."""
        keys = self.client.keys(f"{self._prefix}*")
        jobs = []
        for key in sorted(keys, reverse=True)[:limit]:
            data = self.client.get(key)
            if data:
                try:
                    jobs.append(JobState.model_validate_json(data))
                except Exception:
                    continue
        return jobs


# In-memory fallback for development without Redis
class InMemoryJobStore:
    """Simple in-memory job store for development/testing."""

    def __init__(self):
        self._jobs: dict[str, JobState] = {}

    async def save(self, job: JobState) -> None:
        self._jobs[job.job_id] = job.model_copy(deep=True)

    async def get(self, job_id: str) -> JobState | None:
        job = self._jobs.get(job_id)
        return job.model_copy(deep=True) if job else None

    async def delete(self, job_id: str) -> None:
        self._jobs.pop(job_id, None)

    async def list_jobs(self, limit: int = 50) -> list[JobState]:
        jobs = sorted(
            self._jobs.values(),
            key=lambda j: j.created_at,
            reverse=True,
        )
        return [j.model_copy(deep=True) for j in jobs[:limit]]


def create_job_store() -> JobStore | InMemoryJobStore:
    """Create the appropriate job store based on Redis availability."""
    try:
        r = redis.from_url(settings.redis_url)
        r.ping()
        logger.info("Using Redis job store")
        return JobStore()
    except Exception:
        logger.warning("Redis not available, using in-memory job store")
        return InMemoryJobStore()
