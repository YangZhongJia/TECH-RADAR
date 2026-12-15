"""Runtime sitemap: one XML document, built from published rows only.

A static file in `public/` went stale and pointed at `localhost:5180`, which
crawlers will happily index. Building it per request means the URLs always match
what the site is actually serving, and drafts can never leak into it.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Agent, AIModel, IntelligenceItem, Project, TestingReview, TestingTool


def _stamp(value: datetime | date | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()[:10]


def build_sitemap(db: Session, base_url: str | None = None) -> str:
    base = (base_url or settings.public_base_url or "").rstrip("/")
    entries: list[tuple[str, str | None]] = [
        ("/", None),
        ("/daily", None),
        ("/projects", None),
        ("/rankings", None),
        ("/topics", None),
        ("/compare", None),
        ("/agents", None),
        ("/models", None),
        ("/about", None),
    ]

    if settings.feature_testing_channel:
        entries.extend(
            [
                ("/testing", None),
                ("/testing/tools", None),
                ("/testing/reviews", None),
                ("/subscribe", None),
            ]
        )

    from app.services.normalization import SITE_TOPICS

    entries.extend((f"/topics/{key}", None) for key, _name, _desc, _kw in SITE_TOPICS)

    for project in db.execute(select(Project).where(Project.content_status == "published")).scalars():
        entries.append((f"/projects/{project.slug}", _stamp(project.last_seen_at)))
    for agent in db.execute(select(Agent).where(Agent.status == "published")).scalars():
        entries.append((f"/agents/{agent.slug}", _stamp(agent.last_seen_at)))
    for model in db.execute(select(AIModel).where(AIModel.content_status == "published")).scalars():
        entries.append((f"/models/{model.slug}", _stamp(model.last_seen_at)))
    for item in db.execute(select(IntelligenceItem).where(IntelligenceItem.status == "published")).scalars():
        entries.append((f"/intelligence/{item.slug}", _stamp(item.published_at or item.collected_at)))

    # The channel's own pages: published tools and reviews only.
    if settings.feature_testing_channel:
        for tool in db.execute(select(TestingTool).where(TestingTool.status == "published")).scalars():
            entries.append((f"/testing/tools/{tool.slug}", _stamp(tool.last_verified_at or tool.updated_at)))
        for review in db.execute(select(TestingReview).where(TestingReview.status == "published")).scalars():
            entries.append((f"/testing/reviews/{review.slug}", _stamp(review.published_at or review.updated_at)))

    # De-duplicate: an intelligence item can point at a project already listed.
    seen: set[str] = set()
    lines: list[str] = []
    for path, stamp in entries:
        if path in seen:
            continue
        seen.add(path)
        lastmod = f"<lastmod>{stamp}</lastmod>" if stamp else ""
        lines.append(f"  <url><loc>{base}{path}</loc>{lastmod}</url>")

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(lines)
        + "\n</urlset>\n"
    )
