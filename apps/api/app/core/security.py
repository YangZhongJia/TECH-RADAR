from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Cookie, Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.db.models import AdminSession, AdminUser
from app.db.session import get_db

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, ValueError):
        return False


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, user: AdminUser) -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    db.add(
        AdminSession(
            user_id=user.id,
            token_hash=_token_hash(token),
            csrf_token=csrf,
            expires_at=datetime.now(UTC) + timedelta(minutes=settings.session_ttl_minutes),
        )
    )
    user.last_login_at = datetime.now(UTC)
    db.commit()
    return token, csrf


def current_session(
    db: Session = Depends(get_db),
    tr_session: str | None = Cookie(default=None, alias="tr_session"),
) -> tuple[AdminUser, AdminSession]:
    if not tr_session:
        raise AppError("UNAUTHORIZED", "请先登录", status_code=401)
    row = db.execute(
        select(AdminSession).where(AdminSession.token_hash == _token_hash(tr_session))
    ).scalar_one_or_none()
    if not row or row.expires_at < datetime.now(UTC):
        raise AppError("UNAUTHORIZED", "登录已过期", status_code=401)
    user = db.get(AdminUser, row.user_id)
    if not user or not user.is_active:
        raise AppError("FORBIDDEN", "账号不可用", status_code=403)
    return user, row


def require_admin(
    request: Request,
    session: tuple[AdminUser, AdminSession] = Depends(current_session),
) -> AdminUser:
    user, row = session
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        csrf = request.headers.get("x-csrf-token", "")
        if not hmac.compare_digest(csrf, row.csrf_token):
            raise AppError("CSRF_FAILED", "CSRF 校验失败", status_code=403)
    return user


def optional_admin(
    db: Session = Depends(get_db),
    tr_session: str | None = Cookie(default=None, alias="tr_session"),
) -> AdminUser | None:
    if not tr_session:
        return None
    row = db.execute(
        select(AdminSession).where(AdminSession.token_hash == _token_hash(tr_session))
    ).scalar_one_or_none()
    if not row or row.expires_at < datetime.now(UTC):
        return None
    return db.get(AdminUser, row.user_id)


def request_id_header(x_request_id: str | None = Header(default=None)) -> str | None:
    return x_request_id
