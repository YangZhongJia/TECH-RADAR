"""Admin CRUD for testing tools and reviews.

Every route requires an admin session; mutating routes also go through the
CSRF check inside `require_admin`. Publication is a separate verb so the
editor's save button never publishes incomplete content by accident.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.public import envelope
from app.core.errors import AppError
from app.core.security import require_admin
from app.db.models import AdminUser
from app.db.session import get_db
from app.schemas.testing import (
    ReviewIn,
    ReviewPatch,
    ToolIn,
    ToolPatch,
    VerifyIn,
)
from app.services import testing as service

router = APIRouter()


def _tool_or_404(db: Session, tool_id: UUID):
    tool = service.get_tool(db, tool_id)
    if tool is None:
        raise AppError("NOT_FOUND", "工具不存在", status_code=404)
    return tool


def _review_or_404(db: Session, review_id: UUID):
    review = service.get_review(db, review_id)
    if review is None:
        raise AppError("NOT_FOUND", "实测不存在", status_code=404)
    return review


# --------------------------------------------------------------------------- #
# tools
# --------------------------------------------------------------------------- #


@router.get("/tools")
def admin_tools(
    request: Request,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
    status: str | None = Query(default=None),
    q: str | None = Query(default=None, min_length=2, max_length=100),
    category: str | None = Query(default=None, max_length=60),
    pricing: list[str] | None = Query(default=None),
    deployment: list[str] | None = Query(default=None),
    verdict: list[str] | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    items, total = service.admin_list_tools(
        db,
        status=status,
        q=q,
        category=category,
        pricing=pricing,
        deployment=deployment,
        verdict=verdict,
        page=page,
        page_size=page_size,
    )
    return envelope(request, items, page=page, page_size=page_size, total=total)


@router.post("/tools", status_code=201)
def admin_create_tool(
    payload: ToolIn,
    request: Request,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
):
    tool = service.create_tool(db, payload)
    return envelope(request, service.admin_tool_out(tool))


@router.get("/tools/{tool_id}")
def admin_tool_detail(
    tool_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
):
    return envelope(request, service.admin_tool_out(_tool_or_404(db, tool_id)))


@router.patch("/tools/{tool_id}")
def admin_update_tool(
    tool_id: UUID,
    payload: ToolPatch,
    request: Request,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
):
    tool = _tool_or_404(db, tool_id)
    return envelope(request, service.admin_tool_out(service.update_tool(db, tool, payload)))


@router.post("/tools/{tool_id}/publish")
def admin_publish_tool(
    tool_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
):
    tool = _tool_or_404(db, tool_id)
    return envelope(request, service.admin_tool_out(service.publish_tool(db, tool)))


@router.post("/tools/{tool_id}/archive")
def admin_archive_tool(
    tool_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
):
    tool = _tool_or_404(db, tool_id)
    return envelope(request, service.admin_tool_out(service.archive_tool(db, tool)))


@router.post("/tools/{tool_id}/verify")
def admin_verify_tool(
    tool_id: UUID,
    request: Request,
    payload: VerifyIn | None = Body(default=None),
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
):
    tool = _tool_or_404(db, tool_id)
    verified_at = payload.verified_at if payload is not None else None
    return envelope(request, service.admin_tool_out(service.verify_tool(db, tool, verified_at)))


# --------------------------------------------------------------------------- #
# reviews
# --------------------------------------------------------------------------- #


@router.get("/reviews")
def admin_reviews(
    request: Request,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
    status: str | None = Query(default=None),
    verdict: str | None = Query(default=None),
    q: str | None = Query(default=None, min_length=2, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    items, total = service.admin_list_reviews(
        db, status=status, verdict=verdict, q=q, page=page, page_size=page_size
    )
    return envelope(request, items, page=page, page_size=page_size, total=total)


@router.post("/reviews", status_code=201)
def admin_create_review(
    payload: ReviewIn,
    request: Request,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
):
    review = service.create_review(db, payload)
    return envelope(request, service.admin_review_out(review))


@router.patch("/reviews/{review_id}")
def admin_update_review(
    review_id: UUID,
    payload: ReviewPatch,
    request: Request,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
):
    review = _review_or_404(db, review_id)
    return envelope(request, service.admin_review_out(service.update_review(db, review, payload)))


@router.post("/reviews/{review_id}/publish")
def admin_publish_review(
    review_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
):
    review = _review_or_404(db, review_id)
    return envelope(request, service.admin_review_out(service.publish_review(db, review)))
