"""Public subscription endpoints: double opt-in, status, preferences, one-click out.

The submit route always answers `202 accepted`. Existing, confirmed,
unsubscribed and brand-new addresses all get the same body, because the only
thing an enumeration attack needs is a different answer.

Tokens travel in the body or in `X-Subscription-Token`; never in a query string,
except for the one-click unsubscribe, which the mail protocol requires to be a
URL.
"""

from __future__ import annotations

import json
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.public import envelope
from app.core.errors import AppError
from app.db.session import get_db
from app.schemas.subscriptions import (
    ConfirmOut,
    PreferencesOut,
    PreferencesPatchIn,
    StatusOut,
    SubscribeIn,
    SubscribeOut,
    TokenIn,
    UnsubscribeOut,
)
from app.services import subscriptions as service
from app.services.visitors import client_ip

router = APIRouter()

_TOKEN_HEADER = "X-Subscription-Token"


async def _token_from_body(request: Request) -> str | None:
    """Read a token from JSON or a form body, without a body schema.

    `POST /unsubscribe` must accept JSON, `application/x-www-form-urlencoded`
    and an empty body: mail clients post `List-Unsubscribe=One-Click` with no
    token at all, and the token arrives in the query string instead.
    """
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > 8192:
        # A one-click request is a few dozen bytes; refuse to buffer an upload.
        return None
    body = await request.body()
    if not body:
        return None
    text = body.decode("utf-8", "ignore").strip()
    if not text:
        return None
    if text.startswith("{"):
        try:
            payload = json.loads(text)
        except ValueError:
            return None
        value = payload.get("token") if isinstance(payload, dict) else None
        return str(value)[:400] if value else None
    values = parse_qs(text)
    value = (values.get("token") or [None])[0]
    return str(value)[:400] if value else None


def _client_ip(request: Request) -> str | None:
    return client_ip(request.headers.get("x-forwarded-for"), request.client.host if request.client else None)


@router.post("", status_code=202)
def subscribe(payload: SubscribeIn, request: Request, db: Session = Depends(get_db)):
    email = service.normalize_email(payload.email)
    if not payload.consent:
        raise AppError("CONSENT_REQUIRED", "请先勾选同意接收邮件", status_code=422)
    if not service.is_valid_email(email):
        raise AppError("INVALID_EMAIL", "请填写有效的邮箱地址", status_code=422)

    digest = service.email_hash(email)
    service.check_subscribe_rate(_client_ip(request), digest)

    subscriber, should_send = service.upsert_request(
        db,
        email=email,
        frequency=payload.frequency,
        interests=payload.interests,
        source=payload.source,
        utm=payload.utm,
        referrer=payload.referrer,
    )
    if should_send:
        # The worker mints the token: one created here could not reach the email
        # it is supposed to appear in.
        service.enqueue_confirmation(subscriber.id)
    return envelope(request, SubscribeOut())


@router.post("/confirm")
def confirm(payload: TokenIn, request: Request, db: Session = Depends(get_db)):
    subscriber = service.confirm(db, payload.token)
    service.enqueue_welcome(subscriber.id)
    return envelope(request, ConfirmOut(status="confirmed", frequency=subscriber.frequency))


@router.post("/unsubscribe")
async def unsubscribe(
    request: Request,
    token: str | None = Query(default=None, max_length=400),
    db: Session = Depends(get_db),
):
    raw = token or await _token_from_body(request)
    # The route is async to read the body; the query itself runs in the thread
    # pool like every other sync route in this app.
    await run_in_threadpool(service.unsubscribe, db, raw)
    # Always 200: a mail client that retries, or a stale link, is not an error.
    return envelope(request, UnsubscribeOut())


@router.get("/status")
def subscription_status(
    request: Request,
    x_subscription_token: str | None = Header(default=None, alias=_TOKEN_HEADER),
    db: Session = Depends(get_db),
):
    return envelope(request, StatusOut(**service.status_for(db, x_subscription_token)))


@router.get("/preferences")
def read_preferences(
    request: Request,
    x_subscription_token: str | None = Header(default=None, alias=_TOKEN_HEADER),
    db: Session = Depends(get_db),
):
    data = service.status_for(db, x_subscription_token)
    return envelope(request, PreferencesOut(status="ok", frequency=data["frequency"], interests=data["interests"]))


@router.patch("/preferences")
def update_preferences(
    payload: PreferencesPatchIn,
    request: Request,
    x_subscription_token: str | None = Header(default=None, alias=_TOKEN_HEADER),
    db: Session = Depends(get_db),
):
    # The header is preferred (it never lands in a log); the body copy exists for
    # clients that cannot set one.
    subscriber = service.update_preferences(
        db,
        payload.token or x_subscription_token,
        frequency=payload.frequency,
        interests=payload.interests,
    )
    return envelope(
        request,
        PreferencesOut(
            status="ok",
            frequency=subscriber.frequency,
            interests=list(subscriber.interests or []),
        ),
    )


@router.post("/resend", status_code=202)
def resend(payload: TokenIn, request: Request, db: Session = Depends(get_db)):
    subscriber = service.find_by_confirm_token(db, payload.token)
    # Only a pending address can be re-sent; anything else is indistinguishable
    # from a forged token, so both answer 404.
    if subscriber is None or subscriber.status != "pending":
        raise AppError("TOKEN_INVALID", "链接无效，请重新提交订阅", status_code=404)
    service.check_resend_rate(payload.token)
    service.enqueue_confirmation(subscriber.id)
    return envelope(request, SubscribeOut())
