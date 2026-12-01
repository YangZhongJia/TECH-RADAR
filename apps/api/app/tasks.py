from __future__ import annotations

import logging
from datetime import UTC, datetime

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.jobs import build_daily_report, run_all_collections, run_collection
from app.services.ranking import compute_rankings

logger = logging.getLogger("techradar.tasks")

celery_app = Celery(
    "techradar",
    broker=settings.redis_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_soft_time_limit=600,
    task_time_limit=900,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        # DATA_SOURCES.md §8 cadence; each source fails in isolation.
        "collect-hackernews": {"task": "techradar.collect", "schedule": crontab(minute="*/30"), "args": ("hackernews",)},
        "collect-github": {"task": "techradar.collect", "schedule": crontab(minute=15, hour="*/3"), "args": ("github",)},
        "collect-huggingface": {"task": "techradar.collect", "schedule": crontab(minute=5, hour="*/6"), "args": ("huggingface",)},
        "collect-arxiv": {"task": "techradar.collect", "schedule": crontab(minute=30, hour=2), "args": ("arxiv",)},
        "collect-swebench": {"task": "techradar.collect", "schedule": crontab(minute=45, hour=4), "args": ("swebench",)},
        "rankings": {"task": "techradar.rankings", "schedule": crontab(minute=0, hour="*/6")},
        "daily-report": {"task": "techradar.daily_report", "schedule": crontab(minute=30, hour=22)},  # 06:30 Asia/Shanghai
    },
)


@celery_app.task(name="techradar.collect", bind=True, max_retries=3, default_retry_delay=300)
def collect(self, source_key: str) -> dict:  # noqa: ANN001
    try:
        return run_collection(source_key, trigger="schedule")
    except Exception as exc:  # noqa: BLE001 - retried by Celery with backoff
        logger.exception("collect failed", extra={"source_code": source_key})
        raise self.retry(exc=exc) from exc


@celery_app.task(name="techradar.collect_all")
def collect_all() -> list[dict]:
    return run_all_collections("schedule")


@celery_app.task(name="techradar.rankings")
def rankings() -> dict:
    db = SessionLocal()
    try:
        return compute_rankings(db)
    finally:
        db.close()


@celery_app.task(name="techradar.daily_report")
def daily_report() -> dict:
    return build_daily_report()


@celery_app.task(name="techradar.heartbeat")
def heartbeat() -> dict:
    return {"at": datetime.now(UTC).isoformat(), "app": settings.app_name}
