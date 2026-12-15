"""Email campaigns: who is in the segment, and how a send proceeds.

Sending is two phases on purpose. `prepare_deliveries` writes one
`email_deliveries` row per recipient first, relying on the
`(campaign_id, subscriber_id)` unique constraint; the worker then only ever
touches `pending`/`failed` rows. That is what makes a retry safe: a `sent` row
is never selected again, whatever the operator does.

Only confirmed subscribers with an address are ever in a segment. A campaign is
bulk mail, and `Precedence: bulk` plus a working one-click unsubscribe is the
price of sending it at all.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.db.models import EmailCampaign, EmailDelivery, Subscriber
from app.services.email import bulk_headers, mask_email, render, render_markdown, send_email
from app.services.subscriptions import manage_token_raw, preferences_url, unsubscribe_url
from app.services.testing_taxonomy import INTERESTS

logger = logging.getLogger("techradar.campaigns")

CAMPAIGN_STATUSES = ("draft", "queued", "sending", "sent", "failed")
SENDABLE_STATUSES = ("draft", "failed")
EDITABLE_STATUSES = ("draft", "failed")
BATCH_SIZE = 100

_SEGMENT_INTEREST_LIMIT = 4


def normalize_segment(segment: Mapping[str, Any] | None) -> dict[str, Any]:
    """Keep the shape stable and force the only audience a campaign may have."""
    raw = segment or {}
    interests = raw.get("interests") or []
    if isinstance(interests, str):
        interests = [interests]
    cleaned_interests = [key for key in dict.fromkeys(interests) if key in INTERESTS][
        :_SEGMENT_INTEREST_LIMIT
    ]
    source = str(raw.get("source") or "").strip()[:80] or None
    # `status` is accepted for forward compatibility but never honoured: mailing
    # an unconfirmed address is what the double opt-in exists to prevent.
    return {"status": ["confirmed"], "interests": cleaned_interests, "source": source}


def segment_conditions(segment: Mapping[str, Any] | None) -> list[Any]:
    clean = normalize_segment(segment)
    conditions: list[Any] = [Subscriber.status == "confirmed", Subscriber.email.is_not(None)]
    if clean["interests"]:
        # JSONB `?` tests for the key/element, so one clause per interest matches
        # any-of without a LIKE that would also hit `ai_testing_tools_extra`.
        conditions.append(
            or_(*[Subscriber.interests.op("?")(interest) for interest in clean["interests"]])
        )
    if clean["source"]:
        conditions.append(
            or_(Subscriber.source == clean["source"], Subscriber.utm_source == clean["source"])
        )
    return conditions


def segment_query(segment: Mapping[str, Any] | None):
    return select(Subscriber).where(*segment_conditions(segment)).order_by(Subscriber.created_at)


def segment_subscriber_ids(db: Session, segment: Mapping[str, Any] | None) -> list[UUID]:
    return [
        row[0]
        for row in db.execute(select(Subscriber.id).where(*segment_conditions(segment))).all()
    ]


def create_campaign(
    db: Session,
    *,
    subject: str,
    body_md: str,
    preheader: str | None = None,
    segment: Mapping[str, Any] | None = None,
    created_by: UUID | None = None,
) -> EmailCampaign:
    campaign = EmailCampaign(
        subject=subject.strip(),
        preheader=(preheader or "").strip() or None,
        body_md=body_md,
        segment=normalize_segment(segment),
        status="draft",
        created_by=created_by,
    )
    db.add(campaign)
    db.commit()
    return campaign


def patch_campaign(db: Session, campaign: EmailCampaign, changes: Mapping[str, Any]) -> EmailCampaign:
    if campaign.status not in EDITABLE_STATUSES:
        raise AppError("CAMPAIGN_NOT_SENDABLE", "活动已在发送或已发送，不能编辑", status_code=409)
    if "subject" in changes and changes["subject"] is not None:
        campaign.subject = str(changes["subject"]).strip()
    if "preheader" in changes:
        value = changes["preheader"]
        campaign.preheader = (str(value).strip() or None) if value is not None else None
    if "body_md" in changes and changes["body_md"] is not None:
        campaign.body_md = str(changes["body_md"])
    if changes.get("segment") is not None:
        campaign.segment = normalize_segment(changes["segment"])
    db.commit()
    return campaign


def _campaign_links(subscriber: Subscriber | None) -> tuple[str, str]:
    """Per-recipient links. Without a subscriber this is a tokenless preview."""
    if subscriber is None:
        placeholder = f"{settings.public_base_url.rstrip('/')}/subscribe/preferences"
        return placeholder, placeholder
    raw = manage_token_raw(subscriber.id, subscriber.manage_token_version)
    return preferences_url(raw), unsubscribe_url(raw)


def render_campaign(
    campaign: EmailCampaign, subscriber: Subscriber | None = None
) -> tuple[str, str, dict[str, str]]:
    manage_url, unsub_url = _campaign_links(subscriber)
    context = {
        "subject": campaign.subject,
        "preheader": campaign.preheader or "",
        "body_html": render_markdown(campaign.body_md),
        "body_text": campaign.body_md,
        "preferences_url": manage_url,
        "unsubscribe_url": unsub_url,
    }
    return (
        render("campaign.html", **context),
        render("campaign.txt", **context),
        bulk_headers(unsub_url),
    )


def preview_html(campaign: EmailCampaign) -> str:
    html, _text, _headers = render_campaign(campaign)
    return html


def prepare_deliveries(db: Session, campaign: EmailCampaign) -> int:
    """Create the delivery ledger before any message leaves.

    Idempotent through `ON CONFLICT DO NOTHING`: re-running a failed campaign
    adds no second row for a subscriber who already has one.
    """
    recipient_ids = segment_subscriber_ids(db, campaign.segment)
    if not recipient_ids:
        raise AppError("CAMPAIGN_EMPTY", "该分群没有已确认的订阅者", status_code=422)

    db.execute(
        pg_insert(EmailDelivery)
        .values([{"campaign_id": campaign.id, "subscriber_id": sid, "status": "pending"} for sid in recipient_ids])
        .on_conflict_do_nothing(index_elements=["campaign_id", "subscriber_id"])
    )
    campaign.total_recipients = len(recipient_ids)
    db.commit()
    return len(recipient_ids)


def start_send(db: Session, campaign: EmailCampaign) -> int:
    """Validate, build the ledger, and mark the campaign queued."""
    if campaign.status not in SENDABLE_STATUSES:
        raise AppError("CAMPAIGN_NOT_SENDABLE", "该活动当前状态不允许发送", status_code=409)
    total = prepare_deliveries(db, campaign)
    campaign.status = "queued"
    db.commit()
    return total


def send_test_email(campaign: EmailCampaign, to: str) -> None:
    # No real recipient exists for a test, so no unsubscribe token is minted and
    # no bulk headers are added: a `List-Unsubscribe` pointing at nothing is a
    # worse signal than none at all.
    html, text, _headers = render_campaign(campaign)
    send_email(to=to, subject=f"[TEST] {campaign.subject}", html=html, text=text)


def send_campaign(db: Session, campaign_id: UUID | str, *, batch_size: int = BATCH_SIZE) -> dict[str, Any]:
    try:
        key = campaign_id if isinstance(campaign_id, UUID) else UUID(str(campaign_id))
    except (TypeError, ValueError) as exc:
        raise AppError("NOT_FOUND", "邮件活动不存在", status_code=404) from exc

    campaign = db.get(EmailCampaign, key)
    if campaign is None:
        raise AppError("NOT_FOUND", "邮件活动不存在", status_code=404)
    if campaign.status not in ("queued", "sending", "failed"):
        raise AppError("CAMPAIGN_NOT_SENDABLE", "该活动不在发送状态", status_code=409)

    campaign.status = "sending"
    db.commit()

    sent = 0
    failed = 0
    processed: set[int] = set()

    while True:
        statement = select(EmailDelivery).where(
            EmailDelivery.campaign_id == campaign.id,
            EmailDelivery.status.in_(("pending", "failed")),
        )
        if processed:
            statement = statement.where(EmailDelivery.id.not_in(processed))
        batch = db.execute(statement.order_by(EmailDelivery.id).limit(batch_size)).scalars().all()
        if not batch:
            break

        for delivery in batch:
            subscriber = db.get(Subscriber, delivery.subscriber_id)
            if subscriber is None or subscriber.status != "confirmed" or not subscriber.email:
                delivery.status = "skipped"
                delivery.error = "subscriber not confirmed"
                continue
            try:
                html, text, headers = render_campaign(campaign, subscriber)
                send_email(to=subscriber.email, subject=campaign.subject, html=html, text=text, headers=headers)
            except Exception as exc:  # noqa: BLE001 - one bad address must not stop the batch
                delivery.status = "failed"
                # Some SMTP errors quote the recipient, so mask the address
                # before the reason is stored or shown in the admin UI.
                reason = str(exc).replace(subscriber.email, mask_email(subscriber.email))
                delivery.error = f"{type(exc).__name__}: {reason}"[:500]
                failed += 1
                logger.warning(
                    "campaign delivery failed",
                    extra={"campaign_id": str(campaign.id), "error_code": type(exc).__name__},
                )
                continue
            delivery.status = "sent"
            delivery.sent_at = datetime.now(UTC)
            subscriber.last_sent_at = delivery.sent_at
            sent += 1

        processed.update(delivery.id for delivery in batch)
        db.commit()

    counts = dict(
        db.execute(
            select(EmailDelivery.status, func.count()).where(EmailDelivery.campaign_id == campaign.id).group_by(
                EmailDelivery.status
            )
        ).all()
    )
    campaign.sent_count = int(counts.get("sent", 0))
    campaign.failed_count = int(counts.get("failed", 0))
    remaining = int(counts.get("pending", 0))
    if remaining == 0 and campaign.failed_count == 0:
        campaign.status = "sent"
        campaign.sent_at = datetime.now(UTC)
    else:
        # Anything left is retryable; `sent` stays terminal in both branches.
        campaign.status = "failed"
    db.commit()

    return {
        "status": campaign.status,
        "sent": sent,
        "failed": failed,
        "pending": remaining,
        "sent_count": campaign.sent_count,
        "failed_count": campaign.failed_count,
    }


def enqueue_campaign(campaign_id: UUID) -> bool:
    from app.services.subscriptions import enqueue_task
    from app.tasks import send_campaign

    return enqueue_task(send_campaign, str(campaign_id))
