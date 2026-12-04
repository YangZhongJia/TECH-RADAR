from __future__ import annotations

import hashlib
import re
from datetime import UTC, date, datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import Text, cast, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.db.models import Agent, AIModel, Feedback, PageView, Project, RankingDefinition, Submission
from app.db.session import get_db
from app.schemas.public import (
    FEEDBACK_CATEGORIES,
    DailyReportOut,
    Envelope,
    FeedbackIn,
    FeedbackOut,
    IntelligenceDetail,
    LikesOut,
    Meta,
    MetricSeries,
    ModelDetail,
    PageViewIn,
    SearchResults,
    SubmissionIn,
    SubmissionOut,
)
from app.services import likes as likes_service
from app.services import queries
from app.services.visitors import classify, client_ip

router = APIRouter()


def envelope(request: Request, data: Any, *, page: int | None = None, page_size: int | None = None, total: int | None = None) -> Envelope:
    return Envelope(
        data=data,
        meta=Meta(
            request_id=getattr(request.state, "request_id", ""),
            timestamp=datetime.now(UTC),
            page=page,
            page_size=page_size,
            total=total,
        ),
    )


@router.get("/home/overview")
def home_overview(request: Request, db: Session = Depends(get_db)):
    return envelope(request, queries.overview(db))


@router.get("/projects")
def list_projects(
    request: Request,
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, min_length=2, max_length=100),
    category: str | None = Query(default=None, max_length=80),
    language: str | None = Query(default=None, max_length=80),
    topic: str | None = Query(default=None, max_length=60),
    sort: Literal["heat", "growth_24h", "growth_7d", "growth_30d", "stars", "updated", "new"] = "heat",
    new_only: bool = False,
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=100),
):
    items, total = queries.list_projects(
        db,
        page=page,
        page_size=page_size,
        q=q,
        category=category,
        language=language,
        topic=topic,
        sort=sort,
        new_only=new_only,
    )
    return envelope(request, items, page=page, page_size=page_size, total=total)


@router.get("/projects/{slug}")
def project_detail(slug: str, request: Request, db: Session = Depends(get_db)):
    detail = queries.get_project(db, slug)
    if detail is None:
        from app.core.errors import AppError

        raise AppError("NOT_FOUND", "项目不存在或尚未发布", status_code=404)
    return envelope(request, detail)


@router.get("/projects/{slug}/metrics")
def project_metrics(slug: str, request: Request, range: Literal["7d", "30d", "90d"] = "30d", db: Session = Depends(get_db)):
    series: MetricSeries | None = queries.project_metrics(db, slug, range)
    if series is None:
        from app.core.errors import AppError

        raise AppError("NOT_FOUND", "项目不存在或尚未发布", status_code=404)
    return envelope(request, series)


@router.get("/rankings")
def rankings(
    request: Request,
    type: str | None = Query(default=None, max_length=80),
    db: Session = Depends(get_db),
):
    if type:
        definition = db.execute(
            select(RankingDefinition).where(RankingDefinition.key == type, RankingDefinition.enabled.is_(True))
        ).scalar_one_or_none()
        if definition is None:
            from app.core.errors import AppError

            raise AppError("NOT_FOUND", "榜单不存在", status_code=404)
        return envelope(request, queries.ranking_out(db, definition))
    out = []
    for summary in queries.ranking_summaries(db):
        definition = db.execute(select(RankingDefinition).where(RankingDefinition.key == summary.key)).scalar_one()
        out.append(queries.ranking_out(db, definition))
    return envelope(request, out)


@router.get("/agents")
def list_agents(
    request: Request,
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=100),
    category: str | None = Query(default=None, max_length=80),
    sort: Literal["heat", "stars", "name"] = "heat",
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=100),
):
    stmt = select(Agent).where(Agent.status == "published")
    if q:
        needle = f"%{q}%"
        stmt = stmt.where(or_(Agent.name.ilike(needle), Agent.description_zh.ilike(needle)))
    if category:
        stmt = stmt.where(Agent.category == category)
    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    order = {"heat": Agent.stars.desc(), "stars": Agent.stars.desc(), "name": Agent.name.asc()}[sort]
    rows = db.execute(stmt.order_by(order).offset((page - 1) * page_size).limit(page_size)).scalars().all()
    return envelope(request, [queries.agent_out(a) for a in rows], page=page, page_size=page_size, total=total)


@router.get("/agents/{slug}")
def agent_detail(slug: str, request: Request, db: Session = Depends(get_db)):
    agent = db.execute(select(Agent).where(Agent.slug == slug, Agent.status == "published")).scalar_one_or_none()
    if agent is None:
        from app.core.errors import AppError

        raise AppError("NOT_FOUND", "Agent 不存在", status_code=404)
    return envelope(request, queries.agent_out(agent))


@router.get("/models")
def list_models(
    request: Request,
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=100),
    provider: str | None = Query(default=None, max_length=120),
    sort: Literal["heat", "likes", "downloads", "name"] = "likes",
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=100),
):
    stmt = select(AIModel).where(AIModel.content_status == "published")
    if q:
        needle = f"%{q}%"
        stmt = stmt.where(or_(AIModel.display_name.ilike(needle), AIModel.model_key.ilike(needle)))
    if provider:
        stmt = stmt.where(AIModel.provider == provider)
    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    order = {
        "heat": AIModel.likes.desc().nullslast(),
        "likes": AIModel.likes.desc().nullslast(),
        "downloads": AIModel.downloads.desc().nullslast(),
        "name": AIModel.display_name.asc(),
    }[sort]
    rows = db.execute(stmt.order_by(order).offset((page - 1) * page_size).limit(page_size)).scalars().all()
    return envelope(request, [queries.model_out(m) for m in rows], page=page, page_size=page_size, total=total)


@router.get("/model-prices")
def model_prices(
    request: Request,
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=100),
    provider: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=60, ge=1, le=200),
):
    """Cheapest per-token list prices, blended 3:1 input:output.

    Every row carries its source URL; nothing here is inferred or estimated.
    """
    return envelope(request, queries.model_price_board(db, provider=provider, q=q, limit=limit))


@router.get("/coding-plans")
def coding_plans(
    request: Request,
    db: Session = Depends(get_db),
    region: str | None = Query(default=None, max_length=20),
    category: str | None = Query(default=None, max_length=120),
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=200, ge=1, le=400),
):
    """Subscription plans ranked by monthly price, cheapest first.

    Distinct from /model-prices: those are per-token rates, these are flat
    monthly bundles with their own allowances.
    """
    return envelope(request, queries.coding_plan_board(db, region=region, category=category, q=q, limit=limit))


@router.get("/models/{slug}")
def model_detail(slug: str, request: Request, db: Session = Depends(get_db)):
    detail: ModelDetail | None = queries.model_detail(db, slug)
    if detail is None:
        from app.core.errors import AppError

        raise AppError("NOT_FOUND", "模型不存在", status_code=404)
    return envelope(request, detail)


@router.get("/intelligence")
def intelligence_list(
    request: Request,
    db: Session = Depends(get_db),
    category: str | None = Query(default=None, max_length=80),
    item_type: str | None = Query(default=None, max_length=40),
    date_filter: date | None = Query(default=None, alias="date"),
    q: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=100),
):
    rows, total = queries.published_intelligence(
        db,
        category=category,
        item_type=item_type,
        day=date_filter,
        q=q,
        limit=page_size,
        offset=(page - 1) * page_size,
    )
    icons = queries.entity_icons(db, rows)
    return envelope(
        request,
        [queries.intelligence_card(i, *icons.get(i.entity_id, (None, None))) for i in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/intelligence/{slug}")
def intelligence_detail(slug: str, request: Request, db: Session = Depends(get_db)):
    detail: IntelligenceDetail | None = queries.intelligence_detail(db, slug)
    if detail is None:
        from app.core.errors import AppError

        raise AppError("NOT_FOUND", "情报不存在或尚未发布", status_code=404)
    return envelope(request, detail)


@router.get("/daily")
def daily_list(request: Request, db: Session = Depends(get_db)):
    return envelope(request, queries.daily_report_list(db))


@router.get("/daily/{report_date}")
def daily_detail(report_date: date, request: Request, db: Session = Depends(get_db)):
    report: DailyReportOut | None = queries.daily_report(db, report_date)
    if report is None:
        from app.core.errors import AppError

        raise AppError("NOT_FOUND", "该日期暂无已发布日报", status_code=404)
    return envelope(request, report)


@router.get("/daily-latest")
def daily_latest(request: Request, db: Session = Depends(get_db)):
    report: DailyReportOut | None = queries.daily_report(db, None)
    if report is None:
        from app.core.errors import AppError

        raise AppError("NOT_FOUND", "暂无已发布日报", status_code=404)
    return envelope(request, report)


@router.get("/languages")
def language_facets(request: Request, db: Session = Depends(get_db)):
    """Languages actually present in published projects, with counts (no invented values)."""
    rows = db.execute(
        select(Project.primary_language, func.count())
        .where(*queries.PUBLISHED_PROJECT, Project.primary_language.is_not(None))
        .group_by(Project.primary_language)
        .order_by(func.count().desc())
    ).all()
    return envelope(
        request,
        [{"key": language, "name": language, "count": int(count)} for language, count in rows],
    )


@router.get("/topics")
def topic_list(request: Request, db: Session = Depends(get_db)):
    return envelope(request, queries.topics(db))


@router.get("/topics/{key}")
def topic_detail(
    key: str,
    request: Request,
    db: Session = Depends(get_db),
    limit: int = Query(default=6, ge=1, le=20),
):
    from app.core.errors import AppError
    from app.services.normalization import TOPIC_DESCRIPTIONS, TOPIC_LABELS

    if key not in TOPIC_LABELS:
        raise AppError("NOT_FOUND", "主题不存在", status_code=404)
    count = int(
        db.execute(
            select(func.count())
            .select_from(Project)
            .where(*queries.PUBLISHED_PROJECT, cast(Project.site_topics, Text).ilike(f'%"{key}"%'))
        ).scalar_one()
    )
    return envelope(
        request,
        {
            "key": key,
            "name_zh": TOPIC_LABELS[key],
            "description": TOPIC_DESCRIPTIONS[key],
            "count": count,
            "top_projects": [p.model_dump() for p in queries.topic_showcase(db, key, limit)],
        },
    )


@router.get("/compare")
def compare(
    request: Request,
    repos: str = Query(min_length=1, max_length=400),
    db: Session = Depends(get_db),
):
    slugs = [part.strip() for part in repos.split(",") if part.strip()]
    if not slugs:
        from app.core.errors import AppError

        raise AppError("VALIDATION_ERROR", "请至少选择一个项目", status_code=422)
    return envelope(request, queries.compare_projects(db, slugs))


@router.get("/benchmarks/{key}/leaderboard")
def benchmark_leaderboard(key: str, request: Request, db: Session = Depends(get_db)):
    data = queries.benchmark_leaderboard(db, key)
    if data is None:
        from app.core.errors import AppError

        raise AppError("NOT_FOUND", "该评测榜不存在", status_code=404)
    return envelope(request, data)


@router.get("/stats/trends")
def stats_trends(request: Request, range: Literal["24h", "7d", "30d"] = "24h", db: Session = Depends(get_db)):
    return envelope(request, queries.trend_series(db, range))


@router.get("/categories")
def category_list(request: Request, db: Session = Depends(get_db)):
    return envelope(request, queries.categories(db))


@router.get("/search")
def search(
    request: Request,
    db: Session = Depends(get_db),
    q: str = Query(min_length=2, max_length=100),
    limit: int = Query(default=5, ge=1, le=20),
):
    needle = f"%{q}%"
    projects = (
        db.execute(
            select(Project)
            .where(
                *queries.PUBLISHED_PROJECT,
                or_(
                    Project.name.ilike(needle),
                    Project.full_name.ilike(needle),
                    Project.description_original.ilike(needle),
                    Project.one_liner_zh.ilike(needle),
                ),
            )
            .order_by(Project.stars.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    items, _ = queries.published_intelligence(db, q=q, limit=limit)
    agents = (
        db.execute(
            select(Agent)
            .where(
                Agent.status == "published",
                or_(Agent.name.ilike(needle), Agent.one_liner_zh.ilike(needle)),
            )
            .limit(limit)
        )
        .scalars()
        .all()
    )
    models = (
        db.execute(
            select(AIModel)
            .where(
                AIModel.content_status == "published",
                or_(AIModel.display_name.ilike(needle), AIModel.description_zh.ilike(needle)),
            )
            .limit(limit)
        )
        .scalars()
        .all()
    )
    icons = queries.entity_icons(db, items)
    return envelope(
        request,
        SearchResults(
            projects=[queries.project_card(p) for p in projects],
            intelligence=[queries.intelligence_card(i, *icons.get(i.entity_id, (None, None))) for i in items],
            agents=[queries.agent_out(a) for a in agents],
            models=[queries.model_out(m) for m in models],
        ),
    )


GITHUB_REPO_RE = re.compile(r"^https://github\.com/([\w.-]+)/([\w.-]+)/?$")

@router.post("/submissions", status_code=201)
def create_submission(payload: SubmissionIn, request: Request, db: Session = Depends(get_db)):
    """Accept a suggested repository. Nothing is published; an operator triages it."""
    match = GITHUB_REPO_RE.match(payload.repo_url.strip())
    if match is None:
        raise AppError("INVALID_REPO_URL", "请输入有效的 GitHub 仓库地址，例如 https://github.com/owner/repo")
    owner, repo = match.group(1), match.group(2).removesuffix(".git")
    full_name = f"{owner}/{repo}"
    # One pending row per repo is enough; repeated clicks should not inflate the queue.
    existing = db.execute(
        select(Submission).where(Submission.repo_full_name == full_name, Submission.status == "pending")
    ).scalar_one_or_none()
    if existing is not None:
        return envelope(request, SubmissionOut(status="pending", repo_full_name=full_name))
    row = Submission(
        repo_url=f"https://github.com/{full_name}",
        repo_full_name=full_name,
        reason=(payload.reason or "").strip() or None,
        submitter_ip=request.client.host if request.client else None,
    )
    db.add(row)
    db.commit()
    return envelope(request, SubmissionOut(status=row.status, repo_full_name=full_name))


@router.get("/avatar")
def avatar(src: str, request: Request):
    """Serve a source's avatar from our own domain.

    Visitors in mainland China cannot reach github.com or the Hugging Face CDN,
    so every avatar rendered as two grey letters. The bytes are still the
    source's own; we just fetch them once, cache them, and hand them over from
    an origin the visitor can actually reach.

    `src` is validated against an allow-list inside the service, so this cannot
    be used as an open proxy. A miss returns 404 and the UI falls back to
    initials, which is exactly the old behaviour.
    """
    from app.services import avatar_proxy

    fetched = avatar_proxy.fetch_cached(src)
    if fetched is None:
        # Do not let the browser remember a miss: the upstream may simply have
        # been unreachable for a moment, and a cached 404 would keep the card on
        # initials until the cache expires.
        return Response(status_code=404, headers={"Cache-Control": "no-store"})
    data, content_type = fetched
    return Response(
        content=data,
        media_type=content_type,
        headers={
            # Immutable for a week: an org avatar changes rarely, and a stale
            # image is a smaller problem than re-fetching on every page view.
            "Cache-Control": "public, max-age=604800, immutable",
        },
    )


@router.get("/likes")
def get_likes(request: Request, db: Session = Depends(get_db)):
    """Current total, and whether this browser already voted."""
    state = likes_service.current_state(request, db)
    return envelope(request, LikesOut(**likes_service.state_payload(state)))


@router.post("/likes")
def create_like(request: Request, response: Response, db: Session = Depends(get_db)):
    """Count one vote per person.

    The request body is ignored on purpose: a client that could send a total
    could also send a fake one. The server reads its own table and returns that.
    """
    state = likes_service.add_like(request, db, response)
    return envelope(request, LikesOut(**likes_service.state_payload(state)))


@router.post("/feedback", status_code=201)
def create_feedback(payload: FeedbackIn, request: Request, db: Session = Depends(get_db)):
    """Accept a message for the operators.

    Free text, so there is no dedupe: two identical complaints from one person
    are two data points, and a repeat usually means the first one went unanswered.
    """
    category = payload.category if payload.category in FEEDBACK_CATEGORIES else "other"
    message = payload.message.strip()
    if len(message) < 4:
        raise AppError("FEEDBACK_TOO_SHORT", "请再多写几个字，方便我们判断问题。")
    row = Feedback(
        category=category,
        message=message,
        page_path=(payload.page_path or "").strip()[:300] or None,
        contact=(payload.contact or "").strip()[:200] or None,
        submitter_ip=client_ip(
            request.headers.get("x-forwarded-for"),
            request.client.host if request.client else None,
        ),
    )
    db.add(row)
    db.commit()
    return envelope(request, FeedbackOut(status=row.status))


@router.post("/pageviews", status_code=204)
def record_page_view(payload: PageViewIn, request: Request, db: Session = Depends(get_db)):
    """Record one public page render. The SPA calls this on every route change.

    The row keeps the real address, the user agent and a verdict, so an operator
    can audit the counter instead of trusting it. Crawlers are still recorded --
    dropping them made "visitors" look clean while leaving no evidence of what
    was excluded.
    """
    path = payload.path.split("?")[0][:300]
    if not path.startswith("/") or path.startswith(("/admin", "/api")):
        return Response(status_code=204)

    raw_ua = request.headers.get("user-agent", "")
    ip = client_ip(request.headers.get("x-forwarded-for"), request.client.host if request.client else None)
    is_bot, reason = classify(ip, raw_ua)

    now = datetime.now(UTC)
    day = now.astimezone(ZoneInfo(settings.timezone)).date()
    # The hash stays the dedupe key: a person reading ten pages is one visitor.
    digest = hashlib.sha256(f"{settings.secret_key}|{day.isoformat()}|{ip}|{raw_ua}".encode()).hexdigest()

    row = db.execute(
        select(PageView).where(
            PageView.view_date == day, PageView.path == path, PageView.visitor_hash == digest
        )
    ).scalar_one_or_none()
    if row is None:
        db.add(
            PageView(
                view_date=day,
                path=path,
                visitor_hash=digest,
                ip=ip,
                user_agent=raw_ua[:500] or None,
                is_bot=is_bot,
                bot_reason=reason,
                hits=1,
            )
        )
    else:
        row.hits += 1
        row.last_seen_at = now
    db.commit()
    return Response(status_code=204)
