"""Admin growth: subscribers, campaigns, funnel, SEO health.

Every route is behind `require_admin`, and `require_admin` already enforces the
CSRF token on anything that is not GET/HEAD/OPTIONS -- so a write cannot be
issued by a page the operator merely visited.

Subscriber data leaves this module masked. The raw address is used for the
segment query and for `send_email`; it is never serialised, exported or logged.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.public import envelope
from app.core.errors import AppError
from app.core.security import require_admin
from app.db.models import AdminUser, EmailCampaign, EmailDelivery, Subscriber
from app.db.session import get_db
from app.schemas.growth import (
    CampaignDetail,
    CampaignIn,
    CampaignOut,
    CampaignPatch,
    CampaignSendOut,
    DeliveryOut,
    FunnelOut,
    SeoHealthOut,
    SourceStatOut,
    SubscriberStatsOut,
    TestCampaignIn,
)
from app.schemas.subscriptions import OkOut, SubscribeOut, SubscriberRowOut
from app.services import analytics as analytics_service
from app.services import campaigns as campaign_service
from app.services import subscriptions as subscriber_service
from app.services.testing_taxonomy import SUBSCRIBER_STATUSES

router = APIRouter(dependencies=[Depends(require_admin)])


def _subscriber_filters(
    *,
    status: str | None,
    source: str | None,
    frequency: str | None,
    q: str | None,
    days: int | None,
) -> list[Any]:
    conditions: list[Any] = []
    if status:
        conditions.append(Subscriber.status == status)
    if source:
        conditions.append(or_(Subscriber.source == source, Subscriber.utm_source == source))
    if frequency:
        conditions.append(Subscriber.frequency == frequency)
    if days:
        conditions.append(Subscriber.created_at >= datetime.now(UTC) - timedelta(days=days))
    if q and q.strip():
        needle = q.strip().lower()
        hashed = subscriber_service.email_hash(needle)
        if "@" in needle:
            # An operator pastes an address; match it exactly or partially. The
            # response is masked either way.
            conditions.append(
                or_(Subscriber.email_hash == hashed, Subscriber.email.ilike(f"%{needle}%"))
            )
        elif len(needle) == 64 and all(char in "0123456789abcdef" for char in needle):
            conditions.append(Subscriber.email_hash == needle)
        else:
            conditions.append(Subscriber.email.ilike(f"%{needle}%"))
    return conditions


def _get_campaign(db: Session, campaign_id: UUID) -> EmailCampaign:
    campaign = db.get(EmailCampaign, campaign_id)
    if campaign is None:
        raise AppError("NOT_FOUND", "邮件活动不存在", status_code=404)
    return campaign


@router.get("/subscribers")
def list_subscribers(
    request: Request,
    db: Session = Depends(get_db),
    status: str | None = None,
    source: str | None = None,
    frequency: str | None = None,
    q: str | None = None,
    days: int | None = Query(default=None, ge=1, le=365),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=50, ge=1, le=200),
):
    if status and status not in SUBSCRIBER_STATUSES:
        raise AppError("VALIDATION_ERROR", "不支持的订阅者状态", status_code=422)
    conditions = _subscriber_filters(status=status, source=source, frequency=frequency, q=q, days=days)
    total = int(
        db.execute(select(func.count()).select_from(Subscriber).where(*conditions)).scalar_one() or 0
    )
    rows = (
        db.execute(
            select(Subscriber)
            .where(*conditions)
            .order_by(Subscriber.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    items = [SubscriberRowOut(**subscriber_service.subscriber_row(row)) for row in rows]
    return envelope(request, items, page=page, page_size=page_size, total=total)


@router.get("/subscribers/stats")
def subscriber_stats(request: Request, db: Session = Depends(get_db)):
    counts = {
        str(key): int(value)
        for key, value in db.execute(select(Subscriber.status, func.count()).group_by(Subscriber.status)).all()
    }
    total = sum(counts.values())
    confirmed = counts.get("confirmed", 0)
    pending = counts.get("pending", 0)
    new_7d = int(
        db.execute(
            select(func.count())
            .select_from(Subscriber)
            .where(Subscriber.created_at >= datetime.now(UTC) - timedelta(days=7))
        ).scalar_one()
        or 0
    )
    denominator = confirmed + pending
    return envelope(
        request,
        SubscriberStatsOut(
            total=total,
            confirmed=confirmed,
            pending=pending,
            unsubscribed=counts.get("unsubscribed", 0),
            bounced=counts.get("bounced", 0),
            deleted=counts.get("deleted", 0),
            new_7d=new_7d,
            confirm_rate=round(confirmed / denominator * 100, 2) if denominator else 0.0,
        ),
    )


@router.get("/subscribers/export.csv")
def export_subscribers(
    status: str | None = None,
    source: str | None = None,
    frequency: str | None = None,
    q: str | None = None,
    days: int | None = Query(default=None, ge=1, le=365),
    db: Session = Depends(get_db),
) -> Response:
    conditions = _subscriber_filters(status=status, source=source, frequency=frequency, q=q, days=days)
    rows = (
        db.execute(select(Subscriber).where(*conditions).order_by(Subscriber.created_at.desc()))
        .scalars()
        .all()
    )
    body = subscriber_service.subscriber_csv(subscriber_service.subscriber_row(row) for row in rows)
    return Response(
        content=body,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="subscribers.csv"',
            "Cache-Control": "no-store",
        },
    )


@router.post("/subscribers/{subscriber_id}/resend", status_code=202)
def resend_confirmation(subscriber_id: UUID, request: Request, db: Session = Depends(get_db)):
    subscriber = subscriber_service.get_subscriber(db, subscriber_id)
    if subscriber is None:
        raise AppError("NOT_FOUND", "订阅者不存在", status_code=404)
    if subscriber.status != "pending":
        raise AppError("INVALID_STATE", "只有待确认的订阅者可以重发确认邮件", status_code=409)
    subscriber_service.enqueue_confirmation(subscriber.id)
    return envelope(request, SubscribeOut())


@router.post("/subscribers/{subscriber_id}/unsubscribe")
def admin_unsubscribe(subscriber_id: UUID, request: Request, db: Session = Depends(get_db)):
    subscriber = subscriber_service.get_subscriber(db, subscriber_id)
    if subscriber is None:
        raise AppError("NOT_FOUND", "订阅者不存在", status_code=404)
    subscriber_service.admin_unsubscribe(db, subscriber)
    return envelope(request, OkOut())


@router.delete("/subscribers/{subscriber_id}")
def delete_subscriber(subscriber_id: UUID, request: Request, db: Session = Depends(get_db)):
    subscriber = subscriber_service.get_subscriber(db, subscriber_id)
    if subscriber is None:
        raise AppError("NOT_FOUND", "订阅者不存在", status_code=404)
    subscriber_service.anonymise(db, subscriber)
    return envelope(request, OkOut())


@router.get("/campaigns")
def list_campaigns(
    request: Request,
    db: Session = Depends(get_db),
    status: str | None = None,
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=100),
):
    if status and status not in campaign_service.CAMPAIGN_STATUSES:
        raise AppError("VALIDATION_ERROR", "不支持的邮件活动状态", status_code=422)
    conditions = [EmailCampaign.status == status] if status else []
    total = int(
        db.execute(select(func.count()).select_from(EmailCampaign).where(*conditions)).scalar_one() or 0
    )
    rows = (
        db.execute(
            select(EmailCampaign)
            .where(*conditions)
            .order_by(EmailCampaign.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    return envelope(
        request,
        [CampaignOut.model_validate(row) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.post("/campaigns", status_code=201)
def create_campaign(
    payload: CampaignIn,
    request: Request,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin),
):
    campaign = campaign_service.create_campaign(
        db,
        subject=payload.subject,
        preheader=payload.preheader,
        body_md=payload.body_md,
        segment=payload.segment,
        created_by=admin.id,
    )
    return envelope(request, CampaignOut.model_validate(campaign))


@router.patch("/campaigns/{campaign_id}")
def patch_campaign(
    campaign_id: UUID,
    payload: CampaignPatch,
    request: Request,
    db: Session = Depends(get_db),
):
    campaign = _get_campaign(db, campaign_id)
    campaign = campaign_service.patch_campaign(db, campaign, payload.model_dump(exclude_unset=True))
    return envelope(request, CampaignOut.model_validate(campaign))


@router.get("/campaigns/{campaign_id}/preview")
def preview_campaign(campaign_id: UUID, db: Session = Depends(get_db)) -> Response:
    campaign = _get_campaign(db, campaign_id)
    html = campaign_service.preview_html(campaign)
    return Response(
        content=html,
        media_type="text/html; charset=utf-8",
        headers={
            # The admin iframes this document; sandbox with no allow-scripts means
            # operator Markdown cannot run anything even if escaping failed.
            "Content-Security-Policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/campaigns/{campaign_id}/test", status_code=202)
def test_campaign(
    campaign_id: UUID,
    payload: TestCampaignIn,
    request: Request,
    db: Session = Depends(get_db),
):
    campaign = _get_campaign(db, campaign_id)
    email = subscriber_service.normalize_email(payload.email)
    if not subscriber_service.is_valid_email(email):
        raise AppError("INVALID_EMAIL", "请填写有效的邮箱地址", status_code=422)
    try:
        campaign_service.send_test_email(campaign, email)
    except Exception as exc:  # noqa: BLE001 - surfaced as a 502, address not logged
        raise AppError("EMAIL_SEND_FAILED", "测试邮件发送失败，请检查邮件配置", status_code=502) from exc
    return envelope(request, SubscribeOut())


@router.post("/campaigns/{campaign_id}/send")
def send_campaign(campaign_id: UUID, request: Request, db: Session = Depends(get_db)):
    campaign = _get_campaign(db, campaign_id)
    total = campaign_service.start_send(db, campaign)
    if not campaign_service.enqueue_campaign(campaign.id):
        # Leave it sendable rather than claiming a send that never queued.
        campaign.status = "draft"
        db.commit()
        raise AppError("EMAIL_SEND_FAILED", "发送队列不可用，请稍后重试", status_code=502)
    return envelope(request, CampaignSendOut(status=campaign.status, total_recipients=total))


@router.get("/campaigns/{campaign_id}")
def campaign_detail(campaign_id: UUID, request: Request, db: Session = Depends(get_db)):
    campaign = _get_campaign(db, campaign_id)
    failures = (
        db.execute(
            select(EmailDelivery)
            .where(EmailDelivery.campaign_id == campaign.id, EmailDelivery.status == "failed")
            .order_by(EmailDelivery.id.desc())
            .limit(20)
        )
        .scalars()
        .all()
    )
    base = CampaignOut.model_validate(campaign)
    return envelope(
        request,
        CampaignDetail(
            **base.model_dump(),
            recent_failures=[DeliveryOut.model_validate(row) for row in failures],
        ),
    )


@router.get("/analytics/funnel")
def funnel(request: Request, days: int = Query(default=30, ge=1, le=365), db: Session = Depends(get_db)):
    return envelope(request, FunnelOut(**analytics_service.funnel(db, days)))


@router.get("/analytics/sources")
def analytics_sources(
    request: Request,
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    return envelope(request, [SourceStatOut(**row) for row in analytics_service.sources(db, days)])


@router.get("/seo/health")
def seo_health(request: Request, db: Session = Depends(get_db)):
    return envelope(request, SeoHealthOut(**analytics_service.seo_health(db)))
