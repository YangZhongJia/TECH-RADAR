from __future__ import annotations

import logging
from datetime import UTC, date, datetime

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.jobs import (
    auto_publish,
    backfill_news_translation,
    build_daily_report,
    publish_due_reports,
    run_all_collections,
    run_collection,
    warm_avatar_cache,
)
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
    # Schedule in the site's own timezone: a "daily" report keyed to the
    # Shanghai calendar must fire near the end of that calendar day, not 06:30
    # the next morning, which built the *previous* day's digest every run.
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_soft_time_limit=600,
    task_time_limit=900,
    broker_connection_retry_on_startup=True,
    # A publish is not worth waiting on: if the broker is unreachable the API
    # should answer and log, not hold the request open.
    broker_transport_options={
        "socket_connect_timeout": 2,
        "socket_timeout": 2,
        "max_retries": 0,
    },
    beat_schedule={
        # DATA_SOURCES.md §8 cadence; each source fails in isolation.
        "collect-hackernews": {"task": "techradar.collect", "schedule": crontab(minute="*/30"), "args": ("hackernews",)},
        "collect-github": {"task": "techradar.collect", "schedule": crontab(minute=15, hour="*/3"), "args": ("github",)},
        "collect-huggingface": {"task": "techradar.collect", "schedule": crontab(minute=5, hour="*/6"), "args": ("huggingface",)},
        "collect-arxiv": {"task": "techradar.collect", "schedule": crontab(minute=30, hour=2), "args": ("arxiv",)},
        # Publisher headlines land overnight so the morning page is already
        # fresh; the trade press publishes on US time, which is our night.
        "collect-ai-news": {"task": "techradar.collect", "schedule": crontab(minute=45, hour=3), "args": ("ai_news",)},
        # Runs after the collection so anything that arrived untranslated is
        # readable before the morning page is opened.
        "translate-news": {
            "task": "techradar.backfill_news_translation",
            "schedule": crontab(minute=20, hour=4),
            "kwargs": {"limit": 60},
        },
        "collect-swebench": {"task": "techradar.collect", "schedule": crontab(minute=45, hour=4), "args": ("swebench",)},
        # Provider price cards change on release, not hourly; once a day is enough
        # and the catalogue is a single 5 MB file.
        "collect-model-prices": {"task": "techradar.collect", "schedule": crontab(minute=20, hour=5), "args": ("model_prices",)},
        # Subscription plans change on release cycles, not daily.
        "collect-coding-plans": {"task": "techradar.collect", "schedule": crontab(minute=35, hour=5), "args": ("coding_plans",)},
        "rankings": {"task": "techradar.rankings", "schedule": crontab(minute=0, hour="*/6")},
        # Avatars come from GitHub's CDN, which a mainland host cannot always
        # reach. Warming the cache twice a day means a reader never waits on it,
        # and a failed fetch is retried next run rather than shown as initials.
        "warm-avatars": {"task": "techradar.warm_avatars", "schedule": crontab(minute=40, hour="*/12")},
        # New projects arrive with a machine-translated blurb. Rewriting the
        # backlog runs inside the cheap window and only touches rows that have
        # never been polished, so a steady state costs one query.
        "polish-copy": {
            "task": "techradar.polish_copy",
            "schedule": crontab(minute=50, hour="2,4,6"),
            "kwargs": {"limit": 40},
        },
        # Hourly. Sources land around the clock — Hacker News every 30 minutes,
        # GitHub every 3 hours — but review used to run twice a day, so anything
        # collected after 13:20 sat invisible until 23:35 and the site moved in
        # two jumps. An hourly sweep keeps the queue shallow enough that a
        # reader sees today's material today, and the per-item confidence bar
        # still decides what is good enough to go out.
        "auto-publish-hourly": {
            "task": "techradar.auto_publish",
            "schedule": crontab(minute=20),
        },
        # 07:10: the overnight collections (arxiv 02:30, news 03:45, prices
        # 05:20) are done, and the site should be current before a reader opens
        # it. Rebuilding the same day's report later is safe: it upserts by
        # report_date, so 23:55 replaces the partial version with the full day.
        "daily-report-morning": {"task": "techradar.daily_report", "schedule": crontab(minute=10, hour=7)},
        "daily-report": {"task": "techradar.daily_report", "schedule": crontab(minute=55, hour=23)},
        # LLM work runs inside the provider's off-peak window (Beijing
        # 00:30-08:30) where the same tokens cost less. Deep analysis is the
        # expensive one: README-sized prompts, so it gets its own slot and a
        # per-run cap instead of a full sweep.
        "deep-analysis": {
            "task": "techradar.deep_analysis",
            "schedule": crontab(minute=10, hour="1,3,5,7"),
            "kwargs": {"limit": 40},
        },
        # Descriptions are one short call each; a full sweep costs cents.
        "enrich-descriptions": {
            "task": "techradar.enrich_descriptions",
            "schedule": crontab(minute=40, hour="2,6"),
        },
        # Model blurbs are assembled from stored fields, so this needs no LLM and
        # no network. It runs right after the Hugging Face collection so a new
        # model never sits on the site without a summary in either language.
        "backfill-model-copy": {
            "task": "techradar.backfill_model_copy",
            "schedule": crontab(minute=50, hour="5"),
        },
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


@celery_app.task(name="techradar.auto_publish")
def auto_publish_task() -> dict:
    """Promote the strongest pending items so the site keeps moving unattended."""
    return auto_publish()


@celery_app.task(name="techradar.backfill_news_translation")
def backfill_news_translation_task(limit: int = 40) -> dict:
    return backfill_news_translation(limit)


@celery_app.task(name="techradar.polish_copy")
def polish_copy(limit: int = 60, force: bool = False) -> dict:
    from app.services.copy_polish import polish_projects

    db = SessionLocal()
    try:
        return polish_projects(db, limit=limit, force=force)
    finally:
        db.close()


@celery_app.task(name="techradar.warm_avatars")
def warm_avatars(limit: int = 200) -> dict:
    return warm_avatar_cache(limit)


@celery_app.task(name="techradar.daily_report")
def daily_report() -> dict:
    """Review, build, then publish — in that order.

    Publishing used to be skipped here: `auto_publish` publishes due reports,
    but the report for today does not exist yet when it runs, and it was built
    afterwards. The draft then sat invisible until the next `auto_publish` at
    13:20 the following day, so the morning page showed the previous day's
    digest. Building and then publishing in the same task closes that gap.

    This task runs twice: just after 07:00, which is what puts the overnight
    collection on the site before anyone opens it, and at 23:55 to fold in the
    rest of the day.
    """
    # Review first: the report only counts published items, so building it
    # before the queue is drained would produce an empty day every time.
    reviewed = auto_publish()
    built = build_daily_report()
    # Publish only the day just built. Anything else on the board is an
    # operator's draft, and the reports page says those stay private until
    # someone presses publish.
    reports = publish_due_reports(date.fromisoformat(built["report_date"]))
    return {**built, "reviewed": reviewed, "reports_published": reports}


@celery_app.task(name="techradar.deep_analysis")
def deep_analysis(limit: int = 25) -> dict:
    from app.services.deep_analysis import run_batch

    return run_batch(limit)


@celery_app.task(name="techradar.enrich_descriptions")
def enrich_descriptions(limit: int = 0) -> dict:
    from app.cli import enrich_descriptions as run_enrich

    return run_enrich(limit)


@celery_app.task(name="techradar.backfill_model_copy")
def backfill_model_copy() -> dict:
    from app.cli import backfill_model_copy as run_backfill

    return {"models": run_backfill()}


@celery_app.task(name="techradar.heartbeat")
def heartbeat() -> dict:
    return {"at": datetime.now(UTC).isoformat(), "app": settings.app_name}


# --- subscriptions and campaigns -------------------------------------------
#
# Every task takes an id, not an address or a token: a broker message must not
# carry PII, and the confirmation token is minted here for the same reason. The
# worker is the only place that holds a raw token, and only long enough to put
# it in the message it is about to send.


@celery_app.task(name="techradar.send_confirmation_email", bind=True, max_retries=3, default_retry_delay=60)
def send_confirmation_email(self, subscriber_id: str) -> dict:  # noqa: ANN001
    from app.services import subscriptions
    from app.services.email import send_email

    db = SessionLocal()
    try:
        subscriber = subscriptions.get_subscriber(db, subscriber_id)
        if subscriber is None or subscriber.status != "pending" or not subscriber.email:
            return {"status": "skipped"}
        # Rotating here is deliberate: a retry invalidates the previous email's
        # link, so the inbox always holds exactly one working confirmation URL.
        subject, html, text = subscriptions.build_confirmation_email(db, subscriber)
        send_email(to=subscriber.email, subject=subject, html=html, text=text)
        subscriptions.record_event(db, subscriber, "email_sent", payload={"kind": "confirmation"})
        return {"status": "sent"}
    except Exception as exc:  # noqa: BLE001 - retried with exponential backoff
        # No traceback here: some SMTP errors quote the recipient, and this log
        # feeds a plain-text aggregator.
        logger.warning(
            "confirmation email failed",
            extra={"task_id": subscriber_id, "error_code": type(exc).__name__},
        )
        raise self.retry(
            exc=RuntimeError("confirmation email send failed"), countdown=60 * (2 ** self.request.retries)
        ) from exc
    finally:
        db.close()


@celery_app.task(name="techradar.send_welcome_email", bind=True, max_retries=3, default_retry_delay=60)
def send_welcome_email(self, subscriber_id: str) -> dict:  # noqa: ANN001
    from app.services import subscriptions
    from app.services.email import send_email

    db = SessionLocal()
    try:
        subscriber = subscriptions.get_subscriber(db, subscriber_id)
        if subscriber is None or subscriber.status != "confirmed" or not subscriber.email:
            return {"status": "skipped"}
        subject, html, text, headers = subscriptions.build_welcome_email(db, subscriber)
        send_email(to=subscriber.email, subject=subject, html=html, text=text, headers=headers)
        subscriptions.record_event(db, subscriber, "email_sent", payload={"kind": "welcome"})
        return {"status": "sent"}
    except Exception as exc:  # noqa: BLE001 - retried with exponential backoff
        logger.warning(
            "welcome email failed",
            extra={"task_id": subscriber_id, "error_code": type(exc).__name__},
        )
        raise self.retry(
            exc=RuntimeError("welcome email send failed"), countdown=60 * (2 ** self.request.retries)
        ) from exc
    finally:
        db.close()


@celery_app.task(name="techradar.send_campaign", bind=True, max_retries=3, default_retry_delay=120)
def send_campaign(self, campaign_id: str) -> dict:  # noqa: ANN001
    from app.services import campaigns

    db = SessionLocal()
    try:
        # The service commits per batch, so a crash resumes from the pending rows
        # and never resends a delivery already marked `sent`.
        return campaigns.send_campaign(db, campaign_id)
    except Exception as exc:  # noqa: BLE001 - retried with exponential backoff
        logger.warning(
            "campaign send failed",
            extra={"task_id": campaign_id, "error_code": type(exc).__name__},
        )
        raise self.retry(
            exc=RuntimeError("campaign send failed"), countdown=120 * (2 ** self.request.retries)
        ) from exc
    finally:
        db.close()
