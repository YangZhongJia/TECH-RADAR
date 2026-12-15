"""Public read API for the /testing channel. Published rows only."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.public import envelope
from app.core.errors import AppError
from app.db.session import get_db
from app.services import testing as service

router = APIRouter()


@router.get("/overview")
def testing_overview(request: Request, db: Session = Depends(get_db)):
    return envelope(request, service.overview(db))


@router.get("/categories")
def testing_categories(request: Request, db: Session = Depends(get_db)):
    return envelope(request, service.categories(db))


@router.get("/tools")
def testing_tools(
    request: Request,
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, min_length=2, max_length=100),
    category: str | None = Query(default=None, max_length=60),
    pricing: list[str] | None = Query(default=None),
    deployment: list[str] | None = Query(default=None),
    verdict: list[str] | None = Query(default=None),
    sort: Literal["featured", "score", "updated", "name"] = "featured",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
):
    items, total = service.list_tools(
        db,
        q=q,
        category=category,
        pricing=pricing,
        deployment=deployment,
        verdict=verdict,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return envelope(request, items, page=page, page_size=page_size, total=total)


@router.get("/tools/{slug}")
def testing_tool_detail(slug: str, request: Request, db: Session = Depends(get_db)):
    detail = service.tool_detail(db, slug)
    if detail is None:
        raise AppError("NOT_FOUND", "工具不存在或尚未发布", status_code=404)
    return envelope(request, detail)


@router.get("/reviews")
def testing_reviews(
    request: Request,
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
):
    items, total = service.list_reviews(db, page=page, page_size=page_size)
    return envelope(request, items, page=page, page_size=page_size, total=total)


@router.get("/reviews/{slug}")
def testing_review_detail(slug: str, request: Request, db: Session = Depends(get_db)):
    detail = service.review_detail(db, slug)
    if detail is None:
        raise AppError("NOT_FOUND", "实测不存在或尚未发布", status_code=404)
    return envelope(request, detail)
