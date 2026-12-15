"""SEO routes that must sit outside /api/v1 (crawlers expect them at the root)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.sitemap import build_sitemap

router = APIRouter()


@router.get("/sitemap.xml")
def sitemap(request: Request, db: Session = Depends(get_db)):
    """Built on request so it always matches what the site serves.

    Cache-Control is short: a published tool should appear without waiting for
    a deploy, and the document is a few kilobytes.
    """
    base = str(request.base_url).rstrip("/")
    xml = build_sitemap(db, base)
    return Response(
        content=xml,
        media_type="application/xml; charset=utf-8",
        headers={"Cache-Control": "public, max-age=600"},
    )
