from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.core.security import (
    create_session,
    hash_password,
    require_admin,
    verify_password,
)
from app.db.models import (
    AdminSession,
    AdminUser,
    Agent,
    AIModel,
    CollectionRun,
    DailyReport,
    DataSource,
    Feedback,
    IntelligenceItem,
    PageView,
    Project,
    ProjectAnalysis,
    ReviewAction,
)
from app.db.session import get_db
from app.schemas.public import (
    AdminAnalytics,
    AdminMe,
    AdminOverview,
    AnalyticsDay,
    AnalyticsPath,
    Envelope,
    FeedbackRow,
    LoginIn,
    ReviewDecision,
    ReviewDetail,
    ReviewPatch,
    ReviewQueueItem,
    SourceOut,
    SourcePatch,
    TaskDetail,
    TaskOut,
    VisitorRow,
)
from app.services.jobs import auto_publish, build_daily_report, run_collection

router = APIRouter()

REVIEW_STATES = ("in_review", "draft", "enriched", "discovered")


def envelope(request: Request, data: Any, **meta: Any) -> Envelope:
    from app.schemas.public import Meta

    return Envelope(data=data, meta=Meta(request_id=getattr(request.state, "request_id", ""), timestamp=datetime.now(UTC), **meta))


def _session_user(request: Request, db: Session) -> AdminUser:
    return require_admin(request, _load_session(request, db))


def _load_session(request: Request, db: Session):
    from app.core.security import current_session

    return current_session(db=db, tr_session=request.cookies.get("tr_session"))


@router.post("/auth/login")
def login(payload: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.execute(select(AdminUser).where(AdminUser.email == payload.username)).scalar_one_or_none()
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise AppError("INVALID_CREDENTIALS", "账号或密码不正确", status_code=401)
    token, csrf = create_session(db, user)
    response.set_cookie(
        "tr_session",
        token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_ttl_minutes * 60,
        path="/",
    )
    return envelope(
        request,
        AdminMe(email=user.email, display_name=user.display_name, role=user.role, csrf_token=csrf),
    )


@router.post("/auth/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get("tr_session")
    if token:
        import hashlib

        db.query(AdminSession).filter(
            AdminSession.token_hash == hashlib.sha256(token.encode()).hexdigest()
        ).delete()
        db.commit()
    response.delete_cookie("tr_session", path="/")
    return envelope(request, {"ok": True})


@router.get("/me")
def me(request: Request, db: Session = Depends(get_db)):
    from app.core.security import current_session

    user, row = current_session(db=db, tr_session=request.cookies.get("tr_session"))
    return envelope(request, AdminMe(email=user.email, display_name=user.display_name, role=user.role, csrf_token=row.csrf_token))


@router.get("/overview")
def overview(request: Request, db: Session = Depends(get_db), _: AdminUser = Depends(require_admin)):
    pending = int(
        db.execute(
            select(func.count()).select_from(IntelligenceItem).where(IntelligenceItem.status.in_(REVIEW_STATES))
        ).scalar_one()
    )
    published = int(
        db.execute(
            select(func.count()).select_from(IntelligenceItem).where(IntelligenceItem.status == "published")
        ).scalar_one()
    )
    last_success = db.execute(select(func.max(DataSource.last_success_at))).scalar_one()
    degraded = int(
        db.execute(select(func.count()).select_from(DataSource).where(DataSource.status == "degraded")).scalar_one()
    )
    return envelope(
        request,
        AdminOverview(
            pending_review=pending,
            published_intelligence=published,
            projects=int(db.execute(select(func.count()).select_from(Project)).scalar_one()),
            agents=int(db.execute(select(func.count()).select_from(Agent)).scalar_one()),
            models=int(db.execute(select(func.count()).select_from(AIModel)).scalar_one()),
            reports=int(db.execute(select(func.count()).select_from(DailyReport)).scalar_one()),
            sources_degraded=degraded,
            last_success_at=last_success,
        ),
    )


@router.get("/review/queue")
def review_queue(
    request: Request,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
    status: str | None = Query(default=None),
    category: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    stmt = select(IntelligenceItem)
    if status:
        stmt = stmt.where(IntelligenceItem.status == status)
    else:
        stmt = stmt.where(IntelligenceItem.status.in_(REVIEW_STATES))
    if category:
        stmt = stmt.where(IntelligenceItem.category == category)
    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    rows = (
        db.execute(stmt.order_by(IntelligenceItem.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
        .scalars()
        .all()
    )
    items = [
        ReviewQueueItem(
            id=row.id,
            slug=row.slug,
            title=row.title,
            summary=row.summary,
            category=row.category,
            item_type=row.item_type,
            status=row.status,
            ai_generated=row.ai_generated,
            confidence=float(row.confidence) if row.confidence is not None else None,
            created_at=row.created_at,
            source_refs=row.source_refs or [],
        )
        for row in rows
    ]
    return envelope(request, items, page=page, page_size=page_size, total=total)


def _review_detail(db: Session, item: IntelligenceItem) -> ReviewDetail:
    entity_snapshot: dict[str, Any] = {}
    entity_slug = None
    if item.entity_type == "project" and item.entity_id:
        project = db.get(Project, item.entity_id)
        if project:
            entity_slug = project.slug
            entity_snapshot = {
                "full_name": project.full_name,
                "stars": project.stars,
                "forks": project.forks,
                "license": project.license_spdx,
                "language": project.primary_language,
                "repository_url": project.repository_url,
                "description": project.description_original,
                "category": project.category_key,
            }
    audit = (
        db.execute(
            select(ReviewAction)
            .where(ReviewAction.target_id == item.id)
            .order_by(ReviewAction.created_at.desc())
            .limit(20)
        )
        .scalars()
        .all()
    )
    return ReviewDetail(
        id=item.id,
        slug=item.slug,
        title=item.title,
        summary=item.summary,
        category=item.category,
        item_type=item.item_type,
        status=item.status,
        ai_generated=item.ai_generated,
        confidence=float(item.confidence) if item.confidence is not None else None,
        created_at=item.created_at,
        source_refs=item.source_refs or [],
        body_md=item.body_md,
        why_it_matters=item.why_it_matters,
        tags=list(item.tags or []),
        entity_type=item.entity_type,
        entity_slug=entity_slug,
        entity_snapshot=entity_snapshot,
        audit_log=[
            {
                "action": a.action,
                "reason": a.reason,
                "created_at": a.created_at.isoformat(),
                "before": a.before_data,
                "after": a.after_data,
            }
            for a in audit
        ],
    )


@router.get("/review/{item_id}")
def review_detail(item_id: UUID, request: Request, db: Session = Depends(get_db), _: AdminUser = Depends(require_admin)):
    item = db.get(IntelligenceItem, item_id)
    if item is None:
        raise AppError("NOT_FOUND", "待审核内容不存在", status_code=404)
    return envelope(request, _review_detail(db, item))


@router.patch("/review/{item_id}")
def review_patch(
    item_id: UUID,
    payload: ReviewPatch,
    request: Request,
    db: Session = Depends(get_db),
    user: AdminUser = Depends(require_admin),
):
    item = db.get(IntelligenceItem, item_id)
    if item is None:
        raise AppError("NOT_FOUND", "待审核内容不存在", status_code=404)
    before = {"title": item.title, "summary": item.summary}
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(item, field, value)
    item.status = "in_review"
    db.add(
        ReviewAction(
            admin_user_id=user.id,
            target_type="intelligence",
            target_id=item.id,
            action="edit",
            before_data=before,
            after_data=payload.model_dump(exclude_none=True),
        )
    )
    db.commit()
    return envelope(request, _review_detail(db, item))


def _transition(db: Session, item: IntelligenceItem, user: AdminUser, action: str, new_status: str, reason: str | None) -> None:
    if item.status == "published" and action in {"approve", "reject"}:
        raise AppError("INVALID_STATE", "已发布内容请使用撤回操作", status_code=409)
    before = {"status": item.status}
    item.status = new_status
    if new_status == "published":
        item.published_at = datetime.now(UTC)
        item.reviewed_by = user.id
    if action == "reject":
        item.reject_reason = reason
    db.add(
        ReviewAction(
            admin_user_id=user.id,
            target_type="intelligence",
            target_id=item.id,
            action=action,
            reason=reason,
            before_data=before,
            after_data={"status": new_status},
        )
    )
    db.commit()


@router.post("/review/{item_id}/approve")
def approve(
    item_id: UUID,
    payload: ReviewDecision,
    request: Request,
    db: Session = Depends(get_db),
    user: AdminUser = Depends(require_admin),
):
    item = db.get(IntelligenceItem, item_id)
    if item is None:
        raise AppError("NOT_FOUND", "待审核内容不存在", status_code=404)
    _transition(db, item, user, "approve", "published", payload.reason)
    if item.entity_type == "project" and item.entity_id:
        project = db.get(Project, item.entity_id)
        analysis = db.execute(
            select(ProjectAnalysis)
            .where(ProjectAnalysis.project_id == item.entity_id)
            .order_by(ProjectAnalysis.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if project is not None and analysis is not None:
            from app.services.normalization import sync_project_copy

            sync_project_copy(project, analysis, db)
            db.commit()
    return envelope(request, _review_detail(db, item))


@router.post("/review/{item_id}/reject")
def reject(
    item_id: UUID,
    payload: ReviewDecision,
    request: Request,
    db: Session = Depends(get_db),
    user: AdminUser = Depends(require_admin),
):
    item = db.get(IntelligenceItem, item_id)
    if item is None:
        raise AppError("NOT_FOUND", "待审核内容不存在", status_code=404)
    _transition(db, item, user, "reject", "rejected", payload.reason or "未填写原因")
    return envelope(request, _review_detail(db, item))


@router.post("/review/{item_id}/archive")
def archive(
    item_id: UUID,
    payload: ReviewDecision,
    request: Request,
    db: Session = Depends(get_db),
    user: AdminUser = Depends(require_admin),
):
    item = db.get(IntelligenceItem, item_id)
    if item is None:
        raise AppError("NOT_FOUND", "待审核内容不存在", status_code=404)
    _transition(db, item, user, "archive", "archived", payload.reason)
    return envelope(request, _review_detail(db, item))


@router.get("/sources")
def sources(request: Request, db: Session = Depends(get_db), _: AdminUser = Depends(require_admin)):
    rows = db.execute(select(DataSource).order_by(DataSource.key)).scalars().all()
    out = []
    for source in rows:
        last_run = (
            db.execute(
                select(CollectionRun)
                .where(CollectionRun.source_id == source.id)
                .order_by(CollectionRun.started_at.desc())
                .limit(1)
            )
            .scalar_one_or_none()
        )
        out.append(
            SourceOut(
                id=source.id,
                key=source.key,
                name=source.name,
                enabled=source.enabled,
                status=source.status,
                base_url=source.base_url,
                last_success_at=source.last_success_at,
                last_error_at=source.last_error_at,
                last_error=source.last_error,
                last_run=(
                    {
                        "status": last_run.status,
                        "started_at": last_run.started_at.isoformat(),
                        "read_count": last_run.read_count,
                        "created_count": last_run.created_count,
                        "updated_count": last_run.updated_count,
                    }
                    if last_run
                    else None
                ),
            )
        )
    return envelope(request, out)


@router.patch("/sources/{source_id}")
def patch_source(
    source_id: UUID,
    payload: SourcePatch,
    request: Request,
    db: Session = Depends(get_db),
    user: AdminUser = Depends(require_admin),
):
    source = db.get(DataSource, source_id)
    if source is None:
        raise AppError("NOT_FOUND", "数据源不存在", status_code=404)
    before = {"enabled": source.enabled}
    source.enabled = payload.enabled
    db.add(
        ReviewAction(
            admin_user_id=user.id,
            target_type="source",
            target_id=source.id,
            action="toggle",
            before_data=before,
            after_data={"enabled": payload.enabled},
        )
    )
    db.commit()
    return envelope(request, {"id": str(source.id), "enabled": source.enabled})


@router.post("/collectors/{source_key}/run")
def run_collector(
    source_key: str,
    request: Request,
    db: Session = Depends(get_db),
    user: AdminUser = Depends(require_admin),
):
    result = run_collection(source_key, trigger="manual")
    db.add(
        ReviewAction(
            admin_user_id=user.id,
            target_type="source",
            target_id=UUID(str(db.execute(select(DataSource.id).where(DataSource.key == source_key)).scalar_one())),
            action="run",
            after_data={"result": result},
        )
    )
    db.commit()
    return envelope(request, result)


@router.get("/tasks")
def tasks(
    request: Request,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    total = int(db.execute(select(func.count()).select_from(CollectionRun)).scalar_one())
    rows = (
        db.execute(select(CollectionRun).order_by(CollectionRun.started_at.desc()).offset((page - 1) * page_size).limit(page_size))
        .scalars()
        .all()
    )
    sources = {s.id: s for s in db.execute(select(DataSource)).scalars().all()}
    items = [
        TaskOut(
            id=row.id,
            source_key=sources[row.source_id].key if row.source_id in sources else "unknown",
            source_name=sources[row.source_id].name if row.source_id in sources else "未知来源",
            status=row.status,
            trigger=row.trigger,
            started_at=row.started_at,
            finished_at=row.finished_at,
            requests=row.requests,
            read_count=row.read_count,
            created_count=row.created_count,
            updated_count=row.updated_count,
            skipped_count=row.skipped_count,
            failed_count=row.failed_count,
            error_summary=row.error_summary,
        )
        for row in rows
    ]
    return envelope(request, items, page=page, page_size=page_size, total=total)


@router.get("/tasks/{task_id}")
def task_detail(task_id: UUID, request: Request, db: Session = Depends(get_db), _: AdminUser = Depends(require_admin)):
    row = db.get(CollectionRun, task_id)
    if row is None:
        raise AppError("NOT_FOUND", "任务不存在", status_code=404)
    source = db.get(DataSource, row.source_id)
    return envelope(
        request,
        TaskDetail(
            id=row.id,
            source_key=source.key if source else "unknown",
            source_name=source.name if source else "未知来源",
            status=row.status,
            trigger=row.trigger,
            started_at=row.started_at,
            finished_at=row.finished_at,
            requests=row.requests,
            read_count=row.read_count,
            created_count=row.created_count,
            updated_count=row.updated_count,
            skipped_count=row.skipped_count,
            failed_count=row.failed_count,
            error_summary=row.error_summary,
            cursor=row.cursor,
        ),
    )


@router.post("/reports/build")
def build_report(
    request: Request,
    db: Session = Depends(get_db),
    user: AdminUser = Depends(require_admin),
    report_date: date | None = None,
):
    # Review before building. The report only counts published items, and
    # auto_publish does not run until 13:20, so an operator who clicks "build"
    # in the morning used to get an empty report for a day that already had 86
    # items waiting. The scheduled task has always done this in this order; the
    # button now matches it.
    reviewed = auto_publish()
    result = build_daily_report(report_date)
    db.add(
        ReviewAction(
            admin_user_id=user.id,
            target_type="report",
            target_id=UUID(int=0),
            action="build",
            after_data={**result, "reviewed": reviewed},
        )
    )
    db.commit()
    return envelope(request, {**result, "reviewed": reviewed})


@router.get("/reports")
def reports(request: Request, db: Session = Depends(get_db), _: AdminUser = Depends(require_admin)):
    rows = db.execute(select(DailyReport).order_by(DailyReport.report_date.desc()).limit(30)).scalars().all()
    return envelope(
        request,
        [
            {
                "id": str(r.id),
                "report_date": r.report_date.isoformat(),
                "title": r.title,
                "status": r.status,
                "published_at": r.published_at.isoformat() if r.published_at else None,
                "items": len(r.items),
            }
            for r in rows
        ],
    )


@router.post("/reports/{report_id}/publish")
def publish_report(
    report_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    user: AdminUser = Depends(require_admin),
):
    report = db.get(DailyReport, report_id)
    if report is None:
        raise AppError("NOT_FOUND", "日报不存在", status_code=404)
    report.status = "published"
    report.published_at = datetime.now(UTC)
    report.reviewed_by = user.id
    db.add(
        ReviewAction(
            admin_user_id=user.id,
            target_type="report",
            target_id=report.id,
            action="publish",
        )
    )
    db.commit()
    return envelope(request, {"id": str(report.id), "status": report.status})


@router.get("/audit")
def audit_log(
    request: Request,
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
    limit: int = Query(default=50, ge=1, le=200),
):
    rows = db.execute(select(ReviewAction).order_by(ReviewAction.created_at.desc()).limit(limit)).scalars().all()
    users = {u.id: u.email for u in db.execute(select(AdminUser)).scalars().all()}
    return envelope(
        request,
        [
            {
                "id": str(a.id),
                "action": a.action,
                "target_type": a.target_type,
                "target_id": str(a.target_id),
                "reason": a.reason,
                "actor": users.get(a.admin_user_id, "system"),
                "created_at": a.created_at.isoformat(),
            }
            for a in rows
        ],
    )


def ensure_admin_user(db: Session) -> None:
    """Bootstrap the single admin account from env; never store a plaintext default."""
    email = settings.admin_username
    if db.execute(select(AdminUser).where(AdminUser.email == email)).scalar_one_or_none():
        return
    password_hash = settings.admin_password_hash
    if not password_hash:
        if not settings.admin_password:
            return
        password_hash = hash_password(settings.admin_password)
    db.add(AdminUser(email=email, display_name="管理员", password_hash=password_hash, role="admin"))
    db.commit()


@router.get("/feedback")
def feedback_queue(
    request: Request,
    status: str = Query("pending", max_length=30),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
):
    """Messages visitors left through the footer form.

    Newest first: a fresh complaint is more urgent than an old one, and the
    operator reads the top of this list, not the bottom.
    """
    query = select(Feedback).order_by(Feedback.created_at.desc()).limit(limit)
    if status != "all":
        query = query.where(Feedback.status == status)
    rows = db.execute(query).scalars().all()
    return envelope(
        request,
        [
            FeedbackRow(
                id=str(row.id),
                category=row.category,
                message=row.message,
                page_path=row.page_path,
                contact=row.contact,
                status=row.status,
                created_at=row.created_at,
            )
            for row in rows
        ],
    )


@router.get("/dashboard")
def dashboard(
    request: Request,
    days: int = Query(30, ge=1, le=180),
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
):
    """Everything an operator checks on one screen; see services.dashboard."""
    from app.services.dashboard import build_dashboard

    return envelope(request, build_dashboard(db, days))


@router.get("/analytics")
def analytics(
    request: Request,
    days: int = Query(30, ge=1, le=180),
    db: Session = Depends(get_db),
    _: AdminUser = Depends(require_admin),
):
    """Daily unique visitors and views, plus the busiest paths.

    Visitors are distinct visitor hashes per day, so a person reading ten pages
    counts once; views count every page render.
    """
    today = datetime.now(UTC).astimezone(ZoneInfo(settings.timezone)).date()

    def day_totals(day):
        visitors = int(
            db.execute(
                select(func.count(func.distinct(PageView.visitor_hash))).where(PageView.view_date == day)
            ).scalar_one()
        )
        views = int(db.execute(select(func.sum(PageView.hits)).where(PageView.view_date == day)).scalar_one() or 0)
        return visitors, views

    today_visitors, today_views = day_totals(today)
    yesterday_visitors, _ = day_totals(today - timedelta(days=1))

    # "Visitors" mixes people with crawlers unless the two are counted apart.
    today_human = int(
        db.execute(
            select(func.count(func.distinct(PageView.visitor_hash))).where(
                PageView.view_date == today, PageView.is_bot.is_(False)
            )
        ).scalar_one()
    )
    today_bot = today_visitors - today_human

    def range_visitors(start_day):
        return int(
            db.execute(
                select(func.count(func.distinct(PageView.visitor_hash))).where(PageView.view_date >= start_day)
            ).scalar_one()
        )

    day_rows = (
        db.execute(
            select(
                PageView.view_date,
                func.count(func.distinct(PageView.visitor_hash)),
                func.sum(PageView.hits),
            )
            .where(PageView.view_date >= today - timedelta(days=days - 1))
            .group_by(PageView.view_date)
            .order_by(PageView.view_date)
        )
        .all()
    )
    path_rows = (
        db.execute(
            select(
                PageView.path,
                func.count(func.distinct(PageView.visitor_hash)),
                func.sum(PageView.hits),
            )
            .where(PageView.view_date >= today - timedelta(days=days - 1))
            .group_by(PageView.path)
            .order_by(func.count(func.distinct(PageView.visitor_hash)).desc())
            .limit(10)
        )
        .all()
    )
    # Per-visitor detail for the day: one row per (visitor, day), with the
    # address, the UA and the reason a crawler was flagged.
    # Group by visitor alone: a browser that updates mid-day would otherwise
    # appear as two people. The address and agent shown are the most recent
    # ones seen, which is what an operator wants to judge.
    visitor_rows = db.execute(
        select(
            PageView.visitor_hash,
            func.max(PageView.ip).label("ip"),
            func.max(PageView.user_agent).label("ua"),
            # PostgreSQL has no max(boolean); any crawler hit marks the visitor.
            func.bool_or(PageView.is_bot).label("is_bot"),
            func.max(PageView.bot_reason).label("bot_reason"),
            func.sum(PageView.hits),
            func.count(func.distinct(PageView.path)),
            func.min(PageView.first_seen_at),
            func.max(PageView.last_seen_at),
        )
        .where(PageView.view_date == today)
        .group_by(PageView.visitor_hash)
        .order_by(func.sum(PageView.hits).desc())
        .limit(300)
    ).all()

    return envelope(
        request,
        AdminAnalytics(
            today_visitors=today_visitors,
            today_views=today_views,
            yesterday_visitors=yesterday_visitors,
            last7_visitors=range_visitors(today - timedelta(days=6)),
            last30_visitors=range_visitors(today - timedelta(days=29)),
            today_human=today_human,
            today_bot=today_bot,
            days=[AnalyticsDay(view_date=d, visitors=v, views=int(s or 0)) for d, v, s in day_rows],
            top_paths=[AnalyticsPath(path=p, visitors=v, views=int(s or 0)) for p, v, s in path_rows],
            visitors=[
                VisitorRow(
                    ip=ip,
                    user_agent=ua,
                    is_bot=bool(bot),
                    bot_reason=reason,
                    views=int(views or 0),
                    paths=int(paths or 0),
                    first_seen_at=first,
                    last_seen_at=last,
                )
                for _h, ip, ua, bot, reason, views, paths, first, last in visitor_rows
            ],
        ),
    )
