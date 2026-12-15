"""Double opt-in subscriptions: hashing, tokens, state changes, CSV.

The invariants, in one place:

* The submit endpoint never reveals whether an address is already known. It
  writes state and returns `accepted`; the token is generated later, in the
  worker, because a token made in the request thread could not be mailed by it.
* A raw token is never stored. `confirm_token_hash` and `manage_token_hash` hold
  sha256 digests, and lookup is an equality match on that digest.
* The manage token is derived, not random:
  `base64url(hmac_sha256(SECRET_KEY, "manage:<id>:<version>"))`. Derivation is
  what lets every task recompute the link for the same subscriber, and bumping
  `manage_token_version` revokes every copy already sitting in a mailbox.
* Email addresses are hashed with a separate PII key, so rotating the session
  key does not turn one reader into two people.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import hmac
import io
import logging
import re
import secrets
import time
from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.db.models import Subscriber, SubscriberEvent
from app.services.email import bulk_headers, mask_email, render
from app.services.testing_taxonomy import FREQUENCIES, INTERESTS

logger = logging.getLogger("techradar.subscriptions")

EMAIL_MIN_LENGTH = 5
EMAIL_MAX_LENGTH = 320
# Deliberately pragmatic: one `@`, a dot in the domain, no whitespace. A stricter
# RFC 5322 grammar rejects addresses that work and still cannot prove delivery.
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

CONFIRM_RESEND_WINDOW_MINUTES = 10
RESEND_LIMIT_PER_HOUR = 3

CSV_COLUMNS = (
    "email_masked",
    "status",
    "frequency",
    "interests",
    "source",
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "created_at",
    "confirmed_at",
    "last_sent_at",
)

_FORMULA_PREFIXES = ("=", "+", "-", "@")

# Fixed-window counters, in-process. Redis replaces them when there is more than
# one API node; on the current single-node deploy this is exact.
_SUBSCRIBE_ATTEMPTS: dict[str, list[float]] = defaultdict(list)
_RESEND_ATTEMPTS: dict[str, list[float]] = defaultdict(list)


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def is_valid_email(email: str) -> bool:
    normalized = normalize_email(email)
    if not EMAIL_MIN_LENGTH <= len(normalized) <= EMAIL_MAX_LENGTH:
        return False
    return bool(_EMAIL_RE.match(normalized))


def email_hash(email: str) -> str:
    """Stable, non-reversible identity for an address."""
    key = (settings.pii_secret or "").encode()
    return hmac.new(key, normalize_email(email).encode(), hashlib.sha256).hexdigest()


def sha256_token(raw: str) -> str:
    return hashlib.sha256((raw or "").encode()).hexdigest()


def manage_token_raw(subscriber_id: UUID | str, version: int) -> str:
    """The only way a manage token exists: recomputed, never stored."""
    message = f"manage:{subscriber_id}:{int(version)}".encode()
    digest = hmac.new((settings.secret_key or "").encode(), message, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def manage_token_hash(subscriber_id: UUID | str, version: int) -> str:
    return sha256_token(manage_token_raw(subscriber_id, version))


def manage_token_valid(stored_hash: str | None, subscriber_id: UUID | str, version: int, raw: str) -> bool:
    """A stored hash only counts if it matches the derivation for this version.

    The version check is the revocation: a bump makes every previously mailed
    raw token derive a different digest, even if a stale hash survived.
    """
    if not stored_hash or not raw:
        return False
    expected = manage_token_hash(subscriber_id, version)
    return hmac.compare_digest(stored_hash, expected) and hmac.compare_digest(expected, sha256_token(raw))


def _set_manage_token(subscriber: Subscriber) -> str:
    if subscriber.id is None:  # column default only fires on INSERT
        raise ValueError("subscriber must be flushed before deriving a manage token")
    raw = manage_token_raw(subscriber.id, subscriber.manage_token_version)
    subscriber.manage_token_hash = sha256_token(raw)
    return raw


def rotate_confirm_token(db: Session, subscriber: Subscriber) -> str:
    """Rotate on every send: only the newest email's link stays valid."""
    raw = secrets.token_urlsafe(32)
    subscriber.confirm_token_hash = sha256_token(raw)
    subscriber.confirm_expires_at = datetime.now(UTC) + timedelta(hours=settings.subscription_confirm_ttl_hours)
    db.commit()
    return raw


def confirm_url(raw: str) -> str:
    return f"{settings.public_base_url.rstrip('/')}/subscribe/confirm#token={quote(raw)}"


def preferences_url(raw: str) -> str:
    return f"{settings.public_base_url.rstrip('/')}/subscribe/preferences#token={quote(raw)}"


def unsubscribe_url(raw: str) -> str:
    return f"{settings.public_base_url.rstrip('/')}{settings.api_prefix}/subscriptions/unsubscribe?token={quote(raw)}"


def get_subscriber(db: Session, subscriber_id: UUID | str) -> Subscriber | None:
    try:
        key = subscriber_id if isinstance(subscriber_id, UUID) else UUID(str(subscriber_id))
    except (TypeError, ValueError):
        return None
    return db.get(Subscriber, key)


def find_by_confirm_token(db: Session, raw: str | None) -> Subscriber | None:
    if not raw:
        return None
    return db.execute(
        select(Subscriber).where(Subscriber.confirm_token_hash == sha256_token(raw))
    ).scalar_one_or_none()


def find_by_manage_token(db: Session, raw: str | None) -> Subscriber | None:
    if not raw:
        return None
    row = db.execute(
        select(Subscriber).where(Subscriber.manage_token_hash == sha256_token(raw))
    ).scalar_one_or_none()
    if row is None:
        return None
    if not manage_token_valid(row.manage_token_hash, row.id, row.manage_token_version, raw):
        return None
    return row


def find_any_token(db: Session, raw: str | None) -> tuple[Subscriber | None, str | None]:
    """Resolve either token kind.

    A pending reader only ever has a confirm token; a confirmed one has a manage
    token. Status and unsubscribe links must work for both.
    """
    if not raw:
        return None, None
    subscriber = find_by_confirm_token(db, raw)
    if subscriber is not None:
        return subscriber, "confirm"
    subscriber = find_by_manage_token(db, raw)
    if subscriber is not None:
        return subscriber, "manage"
    return None, None


def record_event(
    db: Session,
    subscriber: Subscriber,
    event: str,
    *,
    source: str | None = None,
    payload: Mapping[str, Any] | None = None,
    commit: bool = True,
) -> None:
    db.add(
        SubscriberEvent(
            subscriber_id=subscriber.id,
            event=event,
            source=source,
            payload=dict(payload or {}),
        )
    )
    if commit:
        db.commit()


def last_requested_at(db: Session, subscriber: Subscriber) -> datetime | None:
    return db.execute(
        select(func.max(SubscriberEvent.created_at)).where(
            SubscriberEvent.subscriber_id == subscriber.id,
            SubscriberEvent.event == "requested",
        )
    ).scalar_one_or_none()


def _clean_text(value: Any, limit: int) -> str | None:
    text = str(value or "").strip()
    return text[:limit] or None


def _utm_value(utm: Any | None, key: str) -> str | None:
    if utm is None:
        return None
    value = utm.get(key) if isinstance(utm, Mapping) else getattr(utm, key, None)
    return _clean_text(value, 160)


def _clean_interests(interests: Iterable[str] | None) -> list[str]:
    return [key for key in dict.fromkeys(interests or []) if key in INTERESTS]


def _clean_frequency(frequency: str | None) -> str:
    return frequency if frequency in FREQUENCIES else "weekly"


def upsert_request(
    db: Session,
    *,
    email: str,
    frequency: str | None = None,
    interests: Iterable[str] | None = None,
    source: str | None = None,
    utm: Mapping[str, Any] | Any | None = None,
    referrer: str | None = None,
) -> tuple[Subscriber, bool]:
    """Create or update the row for this address.

    Returns `(subscriber, should_send_confirmation)`. The caller enqueues; this
    function commits the state and the audit events but never touches a token.
    """
    normalized = normalize_email(email)
    digest = email_hash(normalized)
    now = datetime.now(UTC)
    clean_frequency = _clean_frequency(frequency)
    clean_interests = _clean_interests(interests)
    clean_source = _clean_text(source, 80)
    clean_referrer = _clean_text(referrer, 2000)

    subscriber = db.execute(
        select(Subscriber).where(Subscriber.email_hash == digest)
    ).scalar_one_or_none()

    events: list[str] = []
    should_send = True

    if subscriber is None:
        subscriber = Subscriber(
            email=normalized,
            email_hash=digest,
            status="pending",
            frequency=clean_frequency,
            interests=clean_interests,
            source=clean_source,
            utm_source=_utm_value(utm, "source"),
            utm_medium=_utm_value(utm, "medium"),
            utm_campaign=_utm_value(utm, "campaign"),
            referrer=clean_referrer,
            consent_at=now,
        )
        db.add(subscriber)
        db.flush()
        events.append("requested")
    elif subscriber.status == "confirmed":
        # Already subscribed: no second confirmation email. The form still
        # updates what they asked for, and the funnel is not polluted with a
        # "requested" that would never become a "confirmed".
        should_send = False
        events.append("preferences_updated")
    elif subscriber.status == "pending":
        previous = last_requested_at(db, subscriber)
        should_send = previous is None or (now - previous) >= timedelta(minutes=CONFIRM_RESEND_WINDOW_MINUTES)
        if should_send:
            events.append("requested")
    else:
        # unsubscribed / deleted / bounced: a fresh opt-in. Rotate the manage
        # token so every unsubscribe link already in their mailbox stops working
        # until this subscription is confirmed again.
        was_subscribed = subscriber.status == "unsubscribed"
        subscriber.status = "pending"
        subscriber.email = normalized
        subscriber.unsubscribed_at = None
        subscriber.bounce_count = 0
        subscriber.confirm_token_hash = None
        subscriber.confirm_expires_at = None
        subscriber.manage_token_version += 1
        subscriber.manage_token_hash = None
        events.extend(["resubscribed", "requested"] if was_subscribed else ["requested"])

    subscriber.email = subscriber.email or normalized
    subscriber.frequency = clean_frequency
    subscriber.interests = clean_interests
    subscriber.source = clean_source or subscriber.source
    subscriber.utm_source = _utm_value(utm, "source") or subscriber.utm_source
    subscriber.utm_medium = _utm_value(utm, "medium") or subscriber.utm_medium
    subscriber.utm_campaign = _utm_value(utm, "campaign") or subscriber.utm_campaign
    subscriber.referrer = clean_referrer or subscriber.referrer
    if subscriber.status == "pending":
        subscriber.consent_at = now

    for event in events:
        db.add(
            SubscriberEvent(
                subscriber_id=subscriber.id,
                event=event,
                source=clean_source,
                payload={"frequency": clean_frequency, "interests": clean_interests},
            )
        )
    db.commit()
    return subscriber, should_send


def confirm(db: Session, raw: str | None) -> Subscriber:
    """Single use: success clears the hash, so a replay lands on TOKEN_INVALID."""
    subscriber = find_by_confirm_token(db, raw)
    if subscriber is None:
        raise AppError("TOKEN_INVALID", "确认链接无效，请重新提交订阅或重新发送确认邮件", status_code=404)

    expires_at = subscriber.confirm_expires_at
    now = datetime.now(UTC)
    if expires_at is not None and expires_at <= now:
        raise AppError("TOKEN_EXPIRED", "确认链接已过期，请重新发送确认邮件", status_code=410)

    subscriber.status = "confirmed"
    subscriber.confirmed_at = now
    subscriber.confirm_token_hash = None
    subscriber.confirm_expires_at = None
    subscriber.unsubscribed_at = None
    subscriber.bounce_count = 0
    # Rotate: links minted before this confirmation belong to an older life.
    subscriber.manage_token_version += 1
    _set_manage_token(subscriber)
    record_event(db, subscriber, "confirmed", payload={"frequency": subscriber.frequency}, commit=False)
    db.commit()
    return subscriber


def unsubscribe(db: Session, raw: str | None) -> Subscriber | None:
    """Idempotent, and silent about unknown tokens: one-click must never 4xx.

    Gmail posts `List-Unsubscribe=One-Click` with no body, so an unknown or
    already-used token is a normal event, not an error.
    """
    subscriber, _kind = find_any_token(db, raw)
    if subscriber is None or subscriber.status == "unsubscribed":
        return None
    return _apply_unsubscribe(db, subscriber, payload={})


def _apply_unsubscribe(db: Session, subscriber: Subscriber, *, payload: Mapping[str, Any]) -> Subscriber:
    subscriber.status = "unsubscribed"
    subscriber.unsubscribed_at = datetime.now(UTC)
    subscriber.confirm_token_hash = None
    subscriber.confirm_expires_at = None
    # Revoke every manage link already delivered; `find_by_manage_token` also
    # re-derives against the version, so a surviving hash cannot be replayed.
    subscriber.manage_token_version += 1
    subscriber.manage_token_hash = None
    record_event(db, subscriber, "unsubscribed", payload=payload, commit=False)
    db.commit()
    return subscriber


def admin_unsubscribe(db: Session, subscriber: Subscriber) -> Subscriber:
    """An operator unsubscribed someone on their behalf (support request)."""
    if subscriber.status == "deleted":
        raise AppError("INVALID_STATE", "该订阅者已删除匿名化，无需退订", status_code=409)
    if subscriber.status == "unsubscribed":
        return subscriber
    return _apply_unsubscribe(db, subscriber, payload={"by": "admin"})


def anonymise(db: Session, subscriber: Subscriber) -> Subscriber:
    """PIPL deletion: blank the address, keep the hash as a suppression key."""
    if subscriber.status == "deleted":
        return subscriber
    subscriber.email = None
    subscriber.status = "deleted"
    subscriber.confirm_token_hash = None
    subscriber.confirm_expires_at = None
    subscriber.manage_token_version += 1
    subscriber.manage_token_hash = None
    record_event(db, subscriber, "deleted", payload={}, commit=False)
    db.commit()
    return subscriber


def status_for(db: Session, raw: str | None) -> dict[str, Any]:
    subscriber, _kind = find_any_token(db, raw)
    if subscriber is None or subscriber.status == "deleted":
        raise AppError("TOKEN_INVALID", "链接无效，请重新提交订阅", status_code=404)
    return {
        "email_masked": mask_email(subscriber.email),
        "status": subscriber.status,
        "frequency": subscriber.frequency,
        "interests": list(subscriber.interests or []),
        "confirmed_at": subscriber.confirmed_at,
    }


def update_preferences(
    db: Session,
    raw: str | None,
    *,
    frequency: str | None = None,
    interests: Iterable[str] | None = None,
) -> Subscriber:
    subscriber, _kind = find_any_token(db, raw)
    if subscriber is None or subscriber.status in ("deleted", "unsubscribed"):
        raise AppError("TOKEN_INVALID", "链接无效，请重新提交订阅", status_code=404)

    if frequency is not None:
        if frequency not in FREQUENCIES:
            raise AppError("INVALID_PREFERENCE", "不支持的发送频率", status_code=422)
        subscriber.frequency = frequency

    if interests is not None:
        subscriber.interests = _clean_interests(interests)

    record_event(
        db,
        subscriber,
        "preferences_updated",
        payload={"frequency": subscriber.frequency, "interests": list(subscriber.interests or [])},
        commit=False,
    )
    db.commit()
    return subscriber


# --- email composition ----------------------------------------------------


def build_confirmation_email(db: Session, subscriber: Subscriber) -> tuple[str, str, str]:
    raw = rotate_confirm_token(db, subscriber)
    url = confirm_url(raw)
    context = {
        "confirm_url": url,
        "subscriber_email_masked": mask_email(subscriber.email),
        "subject": "确认订阅｜测试雷达",
    }
    return (
        "确认订阅｜测试雷达",
        render("confirm.html", **context),
        render("confirm.txt", **context),
    )


def build_welcome_email(db: Session, subscriber: Subscriber) -> tuple[str, str, str, dict[str, str]]:
    raw = _set_manage_token(subscriber)
    db.commit()
    manage_url = preferences_url(raw)
    unsub_url = unsubscribe_url(raw)
    context = {
        "preferences_url": manage_url,
        "unsubscribe_url": unsub_url,
        "subscriber_email_masked": mask_email(subscriber.email),
        "subject": "订阅成功｜每周一，3 个值得试的 AI 测试工具",
    }
    return (
        "订阅成功｜每周一，3 个值得试的 AI 测试工具",
        render("welcome.html", **context),
        render("welcome.txt", **context),
        bulk_headers(unsub_url),
    )


# --- rate limits ----------------------------------------------------------


def _allow(store: dict[str, list[float]], key: str, limit: int, window_seconds: float) -> bool:
    now = time.monotonic()
    bucket = [stamp for stamp in store.get(key, []) if now - stamp < window_seconds]
    if len(bucket) >= limit:
        store[key] = bucket
        return False
    bucket.append(now)
    store[key] = bucket
    return True


def check_subscribe_rate(ip: str | None, digest: str) -> None:
    limit = max(1, int(settings.rate_limit_subscribe_per_hour))
    if not _allow(_SUBSCRIBE_ATTEMPTS, f"{ip or 'unknown'}:{digest}", limit, 3600):
        raise AppError("SUBSCRIBE_RATE_LIMITED", "提交过于频繁，请稍后再试", status_code=429)


def check_resend_rate(raw: str) -> None:
    # Keyed by digest: the in-process map must not hold a live token.
    if not _allow(_RESEND_ATTEMPTS, sha256_token(raw), RESEND_LIMIT_PER_HOUR, 3600):
        raise AppError("RATE_LIMITED", "重发过于频繁，请稍后再试", status_code=429)


def reset_rate_limits() -> None:
    """Test hook; production never calls this."""
    _SUBSCRIBE_ATTEMPTS.clear()
    _RESEND_ATTEMPTS.clear()


# --- admin views and CSV --------------------------------------------------


def subscriber_row(subscriber: Subscriber) -> dict[str, Any]:
    return {
        "id": subscriber.id,
        "email_masked": mask_email(subscriber.email),
        "status": subscriber.status,
        "frequency": subscriber.frequency,
        "interests": list(subscriber.interests or []),
        "source": subscriber.source,
        "utm_source": subscriber.utm_source,
        "utm_medium": subscriber.utm_medium,
        "utm_campaign": subscriber.utm_campaign,
        "created_at": subscriber.created_at,
        "confirmed_at": subscriber.confirmed_at,
        "last_sent_at": subscriber.last_sent_at,
    }


def csv_cell(value: Any) -> str:
    """Neutralise spreadsheet formulas before Excel decides they are code."""
    text = "" if value is None else str(value)
    if text.startswith(_FORMULA_PREFIXES):
        return "'" + text
    return text


def subscriber_csv(rows: Iterable[Mapping[str, Any]]) -> str:
    """Masked-only export, UTF-8 BOM so Excel opens it as Chinese."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)
    for row in rows:
        cells = []
        for column in CSV_COLUMNS:
            value = row.get(column)
            if isinstance(value, list | tuple):
                value = ",".join(str(item) for item in value)
            cells.append(csv_cell(value))
        writer.writerow(cells)
    return "\ufeff" + buffer.getvalue()


# --- queueing -------------------------------------------------------------


def _broker_reachable(timeout: float = 1.0) -> bool:
    """Cheap liveness probe before publishing.

    Kombu dials the broker with its own retry/backoff, so `apply_async` can hold
    a request for a minute when Redis is down even with `retry=False`. One
    second of socket connect is enough to answer "should I hand this off".
    """
    import socket
    from urllib.parse import urlsplit

    from app.core.config import settings

    try:
        parts = urlsplit(settings.redis_url)
        host = parts.hostname or "localhost"
        port = parts.port or 6379
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def enqueue_task(task: Any, *args: Any) -> bool:
    """Publish a task without letting a missing broker stall the request.

    `delay()` retries the broker connection, which turned a 20 ms subscribe
    request into a 30 s timeout when Redis was down. Publishing is best-effort
    here: the subscriber row is already committed, and the caller logs the
    failure so an operator can resend.
    """
    if not _broker_reachable():
        logger.error("task enqueue skipped: broker unreachable", extra={"task": getattr(task, "name", "unknown")})
        return False
    try:
        task.apply_async(args=args, retry=False)
        return True
    except Exception:  # noqa: BLE001 - a missing broker must not fail the request
        # Error, not warning: the subscriber will never receive this email and
        # nothing else retries it, so an operator has to notice.
        logger.error("task enqueue failed", extra={"task": getattr(task, "name", "unknown")})
        return False


def enqueue_confirmation(subscriber_id: UUID) -> bool:
    from app.tasks import send_confirmation_email

    return enqueue_task(send_confirmation_email, str(subscriber_id))


def enqueue_welcome(subscriber_id: UUID) -> bool:
    from app.tasks import send_welcome_email

    return enqueue_task(send_welcome_email, str(subscriber_id))
