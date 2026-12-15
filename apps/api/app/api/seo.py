"""SEO routes that must sit outside /api/v1 (crawlers expect them at the root)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.sitemap import build_sitemap

router = APIRouter()


@router.get("/sitemap.xml")
def sitemap(db: Session = Depends(get_db)):
    """Built on request so it always matches what the site serves.

    The base URL comes from configuration, never from the request: TLS ends at
    Caddy, so `request.base_url` reports http:// and every crawler would be told
    to index an insecure duplicate of the site. Cache-Control stays short so a
    published tool shows up without waiting for a deploy.
    """
    xml = build_sitemap(db)
    return Response(
        content=xml,
        media_type="application/xml; charset=utf-8",
        headers={"Cache-Control": "public, max-age=600"},
    )
