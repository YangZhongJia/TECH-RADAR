"""First-party analytics: event intake, the growth funnel, source attribution.

No third-party script is involved. A visitor is a salted digest of IP + UA + the
local calendar day, which is the same scheme `POST /pageviews` already uses: it
cannot be reversed, it rotates at midnight, and a crawl of ten pages is one
visitor. The funnel therefore counts visitor-days, which is honest enough for
direction and useless as a financial ledger -- as documented.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.db.models import AnalyticsEvent, Subscriber, SubscriberEvent, TestingReview, TestingTool
from app.services.visitors import classify

EVENT_NAMES = (
    "page_view",
    "subscribe_view",
    "subscribe_submit",
    "subscribe_confirm",
    "unsubscribe",
    "tool_outbound_click",
    "review_view",
)
EVENT_NAME_SET = frozenset(EVENT_NAMES)

_BLOCKED_PREFIXES = ("/admin", "/api")
_UTM_KEYS = (("source", 120), ("medium", 120), ("campaign", 160), ("content", 160), ("term", 160))
_UTM_MODEL_FIELDS = {
    "source": "utm_source",
    "medium": "utm_medium",
    "campaign": "utm_campaign",
    "content": "utm_content",
    "term": "utm_term",
}


def local_day(now: datetime | None = None) -> date:
    moment = now or datetime.now(UTC)
    return moment.astimezone(ZoneInfo(settings.timezone)).date()


def day_start_utc(day: date) -> datetime:
    """The instant a local calendar day began, as UTC."""
    local = datetime.combine(day, time.min, tzinfo=ZoneInfo(settings.timezone))
    return local.astimezone(UTC)


def visitor_hash(ip: str | None, user_agent: str | None, day: date) -> str:
    """Same digest scheme as the existing page-view counter, so counts agree."""
    raw = f"{settings.secret_key}|{day.isoformat()}|{ip or ''}|{user_agent or ''}"
    return hashlib.sha256(raw.encode()).hexdigest()


def path_allowed(path: str) -> bool:
    return path.startswith("/") and not path.startswith(_BLOCKED_PREFIXES)


def _human() -> Any:
    """Crawler traffic is recorded but never counted as a visit.

    `analytics_events` has no bot column, so the verdict rides in the payload
    under an underscore key the client cannot set: `record_event` writes it
    after the request body has been copied.
    """
    return func.coalesce(AnalyticsEvent.payload.op("->>")("_bot"), "false") != "true"


def _truncate(value: Any, limit: int) -> str | None:
    text = str(value or "").strip()
    return text[:limit] or None


def _utm_field(utm: Any | None, key: str, limit: int) -> str | None:
    if utm is None:
        return None
    value = utm.get(key) if isinstance(utm, Mapping) else getattr(utm, key, None)
    return _truncate(value, limit)


def record_event(
    db: Session,
    *,
    name: str,
    path: str,
    referrer: str | None = None,
    utm: Any | None = None,
    metadata: Mapping[str, Any] | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    session_id: str | None = None,
) -> bool:
    """Write one event. Returns False when the event was ignored on purpose."""
    if name not in EVENT_NAME_SET:
        raise AppError("INVALID_EVENT", "不支持的事件类型", status_code=422)

    clean_path = (path or "").split("?")[0][:300]
    if not path_allowed(clean_path):
        # Admin and API traffic is not public behaviour; drop it silently so the
        # endpoint stays a no-op a client cannot probe.
        return False

    day = local_day()
    digest = visitor_hash(ip, user_agent, day)

    if name == "page_view":
        seen = db.execute(
            select(AnalyticsEvent.id)
            .where(
                AnalyticsEvent.event_name == "page_view",
                AnalyticsEvent.path == clean_path,
                AnalyticsEvent.visitor_hash == digest,
                AnalyticsEvent.created_at >= day_start_utc(day),
            )
            .limit(1)
        ).first()
        if seen is not None:
            return False

    utm_fields = {
        _UTM_MODEL_FIELDS[key]: _utm_field(utm, key, limit) for key, limit in _UTM_KEYS
    }
    payload = dict(metadata or {})
    is_bot, bot_reason = classify(ip, user_agent)
    payload["_bot"] = is_bot
    if bot_reason:
        payload["_bot_reason"] = bot_reason
    db.add(
        AnalyticsEvent(
            event_name=name,
            path=clean_path,
            visitor_hash=digest,
            session_id=_truncate(session_id, 64),
            referrer=_truncate(referrer, 2000),
            payload=payload,
            **utm_fields,
        )
    )
    db.commit()
    return True


# --- admin analytics ------------------------------------------------------


def _distinct(db: Session, column: Any, *criteria: Any) -> int:
    return int(
        db.execute(select(func.count(func.distinct(column))).where(*criteria)).scalar_one() or 0
    )


def _rate(numerator: int, denominator: int) -> float:
    if not denominator:
        return 0.0
    return round(numerator / denominator * 100, 2)


def _source_visits(db: Session, since: datetime) -> dict[str, int]:
    source = func.coalesce(func.nullif(AnalyticsEvent.utm_source, ""), "direct")
    rows = db.execute(
        select(source.label("source"), func.count(func.distinct(AnalyticsEvent.visitor_hash)))
        .where(
            AnalyticsEvent.event_name == "page_view",
            AnalyticsEvent.path.like("/testing%"),
            AnalyticsEvent.created_at >= since,
            _human(),
        )
        .group_by(source)
    ).all()
    return {str(key): int(count) for key, count in rows}


def sources(db: Session, days: int = 30) -> list[dict[str, Any]]:
    """Per-channel submits and confirms, with the visits that preceded them.

    Attribution follows the subscriber row: `utm_source`, then the on-site
    `source`, then `direct`. A source that only produced visits still appears,
    because an operator asks "what did this channel send us".
    """
    since = datetime.now(UTC) - timedelta(days=max(1, days))
    source = func.coalesce(
        func.nullif(Subscriber.utm_source, ""),
        func.nullif(Subscriber.source, ""),
        "direct",
    )
    rows = db.execute(
        select(
            source.label("source"),
            SubscriberEvent.event,
            func.count(func.distinct(SubscriberEvent.subscriber_id)),
        )
        .join(Subscriber, Subscriber.id == SubscriberEvent.subscriber_id)
        .where(
            SubscriberEvent.event.in_(("requested", "confirmed")),
            SubscriberEvent.created_at >= since,
        )
        .group_by(source, SubscriberEvent.event)
    ).all()

    merged: dict[str, dict[str, Any]] = {}
    for key, count in _source_visits(db, since).items():
        merged[key] = {"source": key, "visits": count, "submits": 0, "confirms": 0}
    for key, event, count in rows:
        bucket = merged.setdefault(str(key), {"source": str(key), "visits": 0, "submits": 0, "confirms": 0})
        if event == "requested":
            bucket["submits"] = int(count)
        elif event == "confirmed":
            bucket["confirms"] = int(count)

    out = []
    for bucket in merged.values():
        bucket["confirm_rate"] = _rate(bucket["confirms"], bucket["submits"])
        out.append(bucket)
    out.sort(key=lambda item: (item["visits"], item["submits"], item["confirms"]), reverse=True)
    return out


def funnel(db: Session, days: int = 30) -> dict[str, Any]:
    span = max(1, days)
    since = datetime.now(UTC) - timedelta(days=span)

    visits = _distinct(
        db,
        AnalyticsEvent.visitor_hash,
        AnalyticsEvent.event_name == "page_view",
        AnalyticsEvent.path.like("/testing%"),
        AnalyticsEvent.created_at >= since,
        _human(),
    )
    subscribe_views = _distinct(
        db,
        AnalyticsEvent.visitor_hash,
        AnalyticsEvent.event_name == "subscribe_view",
        AnalyticsEvent.created_at >= since,
        _human(),
    )
    submits = _distinct(
        db, SubscriberEvent.subscriber_id, SubscriberEvent.event == "requested", SubscriberEvent.created_at >= since
    )
    confirms = _distinct(
        db, SubscriberEvent.subscriber_id, SubscriberEvent.event == "confirmed", SubscriberEvent.created_at >= since
    )
    unsubscribes = _distinct(
        db, SubscriberEvent.subscriber_id, SubscriberEvent.event == "unsubscribed", SubscriberEvent.created_at >= since
    )

    return {
        "range_days": span,
        "visits": visits,
        "subscribe_views": subscribe_views,
        "submits": submits,
        "confirms": confirms,
        "unsubscribes": unsubscribes,
        "rates": {
            "visit_to_submit": _rate(submits, visits),
            "submit_to_confirm": _rate(confirms, submits),
            "confirm_to_unsub": _rate(unsubscribes, confirms),
        },
        "sources": sources(db, span),
    }


def _count(db: Session, model: Any, *criteria: Any) -> int:
    return int(db.execute(select(func.count()).select_from(model).where(*criteria)).scalar_one() or 0)


def _blank(column: Any) -> Any:
    return or_(column.is_(None), column == "")


def seo_health(db: Session) -> dict[str, Any]:
    """Which published pages are missing the fields search needs."""
    published_tools = TestingTool.status == "published"
    published_reviews = TestingReview.status == "published"
    tools = _count(db, TestingTool, published_tools)
    reviews = _count(db, TestingReview, published_reviews)
    return {
        "tools_published": tools,
        "reviews_published": reviews,
        "tools_missing_seo_title": _count(db, TestingTool, published_tools, _blank(TestingTool.seo_title)),
        "tools_missing_seo_description": _count(
            db, TestingTool, published_tools, _blank(TestingTool.seo_description)
        ),
        "tools_missing_description": _count(
            db, TestingTool, published_tools, _blank(TestingTool.description_md_zh)
        ),
        "tools_never_verified": _count(db, TestingTool, published_tools, TestingTool.last_verified_at.is_(None)),
        "reviews_missing_seo_title": _count(
            db, TestingReview, published_reviews, _blank(TestingReview.seo_title)
        ),
        "reviews_missing_seo_description": _count(
            db, TestingReview, published_reviews, _blank(TestingReview.seo_description)
        ),
        "reviews_missing_body": _count(db, TestingReview, published_reviews, _blank(TestingReview.body_md)),
        "sitemap_urls": {"tools": tools, "reviews": reviews, "total": tools + reviews},
    }
