from __future__ import annotations

import hashlib
import hmac
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Request, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import SiteLike
from app.services.visitors import client_ip

# Votes that predate the feature. Kept as a constant rather than 79 fabricated
# rows: a row is evidence that a person voted, and inventing 79 of them would
# make the table lie. The public total is this number plus real rows, so the
# site opens at 79 and only ever moves when someone actually clicks.
SEED_LIKES = 79

COOKIE_NAME = "tr_voter"
COOKIE_MAX_AGE = 60 * 60 * 24 * 365 * 2


@dataclass(frozen=True)
class LikeState:
    total: int
    liked: bool


def _sign(value: str) -> str:
    return hmac.new(settings.secret_key.encode(), value.encode(), hashlib.sha256).hexdigest()


def _voter_key(token: str) -> str:
    """Salted digest of the cookie. The raw token never reaches the database."""
    return hashlib.sha256(f"{settings.secret_key}|voter|{token}".encode()).hexdigest()


def _fingerprint(request: Request) -> str:
    """IP + UA, deliberately not rotated by day.

    Page views rotate daily so "visitors today" counts people, not requests. A
    like is permanent, so its identity must be too: rotating this would let the
    same person vote again tomorrow by clearing their cookie.
    """
    ip = client_ip(request.headers.get("x-forwarded-for"), request.client.host if request.client else None)
    ua = request.headers.get("user-agent", "")
    return hashlib.sha256(f"{settings.secret_key}|fingerprint|{ip}|{ua}".encode()).hexdigest()


def _read_token(request: Request) -> str | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token or len(token) > 128:
        return None
    try:
        uuid.UUID(token)
    except ValueError:
        return None
    return token


def total_likes(db: Session) -> int:
    real = db.execute(select(func.count()).select_from(SiteLike)).scalar_one()
    return SEED_LIKES + int(real)


def current_state(request: Request, db: Session) -> LikeState:
    token = _read_token(request)
    if token is None:
        return LikeState(total=total_likes(db), liked=False)
    key = _voter_key(token)
    exists = db.execute(select(SiteLike.id).where(SiteLike.voter_key == key)).scalar_one_or_none()
    return LikeState(total=total_likes(db), liked=exists is not None)


def add_like(request: Request, db: Session, response: Response) -> LikeState:
    """Record one vote. Idempotent per person; never trusts a client-sent count.

    Two unique constraints guard the count: the cookie-derived key catches the
    same browser, and the fingerprint catches a browser that threw its cookie
    away. Both are checked here rather than relying on the index alone, so a
    repeat click returns the existing state instead of a 500.
    """
    token = _read_token(request)
    if token is None:
        token = str(uuid.uuid4())
    key = _voter_key(token)
    fingerprint = _fingerprint(request)
    ip = client_ip(request.headers.get("x-forwarded-for"), request.client.host if request.client else None)
    ua = request.headers.get("user-agent", "")

    already = db.execute(select(SiteLike.id).where(SiteLike.voter_key == key)).scalar_one_or_none()
    if already is None:
        # A fresh cookie from a browser that already voted is the same person.
        same_client = db.execute(select(SiteLike.id).where(SiteLike.fingerprint == fingerprint)).scalar_one_or_none()
        if same_client is None:
            row = SiteLike(
                voter_key=key,
                fingerprint=fingerprint,
                ip=ip,
                user_agent=ua[:500] or None,
            )
            db.add(row)
            try:
                db.commit()
            except IntegrityError:
                # Two clicks raced past the SELECT; the constraint is the truth.
                db.rollback()

    _set_cookie(response, token)
    # Built from the token just used, not re-read from the request: the request
    # cookie is whatever the browser sent, which on a first visit is nothing.
    return LikeState(total=total_likes(db), liked=True)


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


def state_payload(state: LikeState) -> dict[str, object]:
    return {
        "total": state.total,
        "liked": state.liked,
        "observed_at": datetime.now(UTC),
    }
