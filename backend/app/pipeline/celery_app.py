"""Celery application configuration for MitoGEx async pipeline execution and scheduled cleanup."""

from __future__ import annotations

import os

from celery import Celery
from celery.schedules import crontab


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


REDIS_URL = os.getenv("REDIS_URL", "").strip()
BROKER_URL = os.getenv("CELERY_BROKER_URL", REDIS_URL or "memory://").strip()
RESULT_BACKEND = os.getenv(
    "CELERY_RESULT_BACKEND",
    REDIS_URL if REDIS_URL else "cache+memory://",
).strip()
ALWAYS_EAGER = _env_bool("CELERY_TASK_ALWAYS_EAGER", default=not bool(REDIS_URL))

celery_app = Celery(
    "mitogex",
    broker=BROKER_URL,
    backend=RESULT_BACKEND,
    include=["app.pipeline.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_always_eager=ALWAYS_EAGER,
    task_eager_propagates=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "cleanup-expired-projects-daily": {
            "task": "app.pipeline.tasks.cleanup_expired_projects_task",
            "schedule": crontab(hour=3, minute=0),
        }
    },
)
