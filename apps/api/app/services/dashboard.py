"""Dashboard aggregation, kept out of the route so it can be tested directly.

Every number here is computed on request. A cached dashboard would be easier to
serve and easier to distrust: the operator opens this page precisely when they
suspect something is stale.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import (
    Agent,
    AIModel,
    CollectionRun,
    DailyReport,
    DailyReportItem,
    DataSource,
    Feedback,
    IntelligenceItem,
    PageView,
    Project,
    RawItem,
    SiteLike,
    Submission,
)
from app.schemas.public import (
    AdminDashboard,
    DashboardCollection,
    DashboardContent,
    DashboardEngagement,
    DashboardHourPoint,
    DashboardPath,
    DashboardSource,
    DashboardTraffic,
    DashboardTrafficPoint,
)
from app.services.likes import SEED_LIKES

REVIEW_STATES = ("in_review", "draft", "pending")


def build_dashboard(db: Session, days: int) -> AdminDashboard:
    """Traffic, engagement, content and source health for the admin dashboard."""
    tz = ZoneInfo(settings.timezone)
    now = datetime.now(UTC)
    today = now.astimezone(tz).date()
    start = today - timedelta(days=days - 1)
    # The equal-length window immediately before this one, for a comparison
    # that is not "30 days against 1 day".
    prev_start = start - timedelta(days=days)
    prev_end = start - timedelta(days=1)

    def totals(start_day: date, end_day: date) -> tuple[int, int]:
        visitors = int(
            db.execute(
                select(func.count(func.distinct(PageView.visitor_hash))).where(
                    PageView.view_date >= start_day, PageView.view_date <= end_day
                )
            ).scalar_one()
        )
        views = int(
            db.execute(
                select(func.coalesce(func.sum(PageView.hits), 0)).where(
                    PageView.view_date >= start_day, PageView.view_date <= end_day
                )
            ).scalar_one()
        )
        return visitors, views

    today_visitors, today_views = totals(today, today)
    yesterday_visitors, yesterday_views = totals(today - timedelta(days=1), today - timedelta(days=1))
    last7_visitors, last7_views = totals(today - timedelta(days=6), today)
    last30_visitors, last30_views = totals(today - timedelta(days=29), today)
    prev_visitors, prev_views = totals(prev_start, prev_end)

    today_human = int(
        db.execute(
            select(func.count(func.distinct(PageView.visitor_hash))).where(
                PageView.view_date == today, PageView.is_bot.is_(False), PageView.hits > 0
            )
        ).scalar_one()
    )
    today_bot = max(0, today_visitors - today_human)

    day_rows = db.execute(
        select(
            PageView.view_date,
            func.count(func.distinct(PageView.visitor_hash)),
            func.coalesce(func.sum(PageView.hits), 0),
            func.count(func.distinct(case((PageView.is_bot.is_(False), PageView.visitor_hash)))),
        )
        .where(PageView.view_date >= start)
        .group_by(PageView.view_date)
        .order_by(PageView.view_date)
    ).all()

    # Hourly shape of today, from the first hit of each visitor-path row. Good
    # enough to answer "when do people read", which is all this is for.
    hour_rows = db.execute(
        select(
            func.extract("hour", func.timezone(settings.timezone, PageView.first_seen_at)).label("h"),
            func.coalesce(func.sum(PageView.hits), 0),
            func.count(func.distinct(PageView.visitor_hash)),
        )
        .where(PageView.view_date == today)
        .group_by("h")
        .order_by("h")
    ).all()

    path_rows = db.execute(
        select(
            PageView.path,
            func.count(func.distinct(PageView.visitor_hash)),
            func.coalesce(func.sum(PageView.hits), 0),
        )
        .where(PageView.view_date >= start)
        .group_by(PageView.path)
        .order_by(func.coalesce(func.sum(PageView.hits), 0).desc())
        .limit(12)
    ).all()

    # Engagement. Likes are rows plus the launch baseline, so the number here
    # matches the button on the site rather than only counting since launch.

    likes_total = SEED_LIKES + int(db.execute(select(func.count()).select_from(SiteLike)).scalar_one())
    likes_today = int(
        db.execute(
            select(func.count()).select_from(SiteLike).where(func.timezone(settings.timezone, SiteLike.created_at) >= datetime.combine(today, datetime.min.time()))
        ).scalar_one()
    )
    likes_7d = int(
        db.execute(
            select(func.count()).select_from(SiteLike).where(
                func.timezone(settings.timezone, SiteLike.created_at)
                >= datetime.combine(today - timedelta(days=6), datetime.min.time())
            )
        ).scalar_one()
    )

    submissions_total = int(db.execute(select(func.count()).select_from(Submission)).scalar_one())
    submissions_7d = int(
        db.execute(
            select(func.count()).select_from(Submission).where(
                func.timezone(settings.timezone, Submission.created_at)
                >= datetime.combine(today - timedelta(days=6), datetime.min.time())
            )
        ).scalar_one()
    )
    submissions_pending = int(
        db.execute(select(func.count()).select_from(Submission).where(Submission.status == "pending")).scalar_one()
    )
    feedback_total = int(db.execute(select(func.count()).select_from(Feedback)).scalar_one())
    feedback_7d = int(
        db.execute(
            select(func.count()).select_from(Feedback).where(
                func.timezone(settings.timezone, Feedback.created_at)
                >= datetime.combine(today - timedelta(days=6), datetime.min.time())
            )
        ).scalar_one()
    )
    feedback_pending = int(
        db.execute(select(func.count()).select_from(Feedback).where(Feedback.status == "pending")).scalar_one()
    )

    published_items = int(
        db.execute(select(func.count()).select_from(IntelligenceItem).where(IntelligenceItem.status == "published")).scalar_one()
    )
    pending_review = int(
        db.execute(
            select(func.count()).select_from(IntelligenceItem).where(IntelligenceItem.status.in_(REVIEW_STATES))
        ).scalar_one()
    )
    published_today = int(
        db.execute(
            select(func.count()).select_from(IntelligenceItem).where(
                IntelligenceItem.status == "published",
                func.timezone(settings.timezone, IntelligenceItem.published_at) >= datetime.combine(today, datetime.min.time()),
            )
        ).scalar_one()
    )
    report_today = db.execute(select(DailyReport).where(DailyReport.report_date == today)).scalar_one_or_none()
    report_today_items = None
    if report_today is not None:
        report_today_items = int(
            db.execute(
                select(func.count()).select_from(DailyReportItem).where(DailyReportItem.report_id == report_today.id)
            ).scalar_one()
        )

    # Per-source health: the last success and the failure count are what tell an
    # operator whether the site is quietly missing a feed.
    source_rows = db.execute(
        select(DataSource).order_by(DataSource.key)
    ).scalars().all()
    range_start_dt = datetime.combine(start, datetime.min.time(), tzinfo=tz).astimezone(UTC)
    run_stats = dict(
        (
            row[0],
            (int(row[1]), int(row[2]), int(row[3])),
        )
        for row in db.execute(
            select(
                CollectionRun.source_id,
                func.count(),
                func.count().filter(CollectionRun.status == "failed"),
                func.count().filter(CollectionRun.status == "success"),
            )
            .where(CollectionRun.started_at >= range_start_dt)
            .group_by(CollectionRun.source_id)
        ).all()
    )
    item_stats = dict(
        (row[0], int(row[1]))
        for row in db.execute(
            select(RawItem.source_id, func.count())
            .where(RawItem.created_at >= range_start_dt)
            .group_by(RawItem.source_id)
        ).all()
    )

    day24 = now - timedelta(hours=24)
    runs_24h = int(db.execute(select(func.count()).select_from(CollectionRun).where(CollectionRun.started_at >= day24)).scalar_one())
    failed_24h = int(
        db.execute(
            select(func.count()).select_from(CollectionRun).where(
                CollectionRun.started_at >= day24, CollectionRun.status == "failed"
            )
        ).scalar_one()
    )
    created_24h = int(
        db.execute(
            select(func.coalesce(func.sum(CollectionRun.created_count), 0)).where(CollectionRun.started_at >= day24)
        ).scalar_one()
    )
    last_run_at = db.execute(select(func.max(CollectionRun.started_at))).scalar_one()

    return AdminDashboard(
        generated_at=now,
        range_days=days,
        traffic=DashboardTraffic(
            today_visitors=today_visitors,
            today_views=today_views,
            today_human=today_human,
            today_bot=today_bot,
            yesterday_visitors=yesterday_visitors,
            yesterday_views=yesterday_views,
            last7_visitors=last7_visitors,
            last7_views=last7_views,
            last30_visitors=last30_visitors,
            last30_views=last30_views,
            prev_visitors=prev_visitors,
            prev_views=prev_views,
            days=[
                DashboardTrafficPoint(
                    view_date=d, visitors=int(v), views=int(s), human=int(h), bot=int(v) - int(h)
                )
                for d, v, s, h in day_rows
            ],
            hours=[
                DashboardHourPoint(hour=int(h), views=int(s), visitors=int(v)) for h, s, v in hour_rows
            ],
            top_paths=[DashboardPath(path=p, visitors=int(v), views=int(s)) for p, v, s in path_rows],
        ),
        engagement=DashboardEngagement(
            likes_total=likes_total,
            likes_today=likes_today,
            likes_7d=likes_7d,
            submissions_total=submissions_total,
            submissions_7d=submissions_7d,
            submissions_pending=submissions_pending,
            feedback_total=feedback_total,
            feedback_7d=feedback_7d,
            feedback_pending=feedback_pending,
        ),
        content=DashboardContent(
            projects=int(db.execute(select(func.count()).select_from(Project)).scalar_one()),
            agents=int(db.execute(select(func.count()).select_from(Agent)).scalar_one()),
            models=int(db.execute(select(func.count()).select_from(AIModel)).scalar_one()),
            reports=int(db.execute(select(func.count()).select_from(DailyReport)).scalar_one()),
            published_items=published_items,
            pending_review=pending_review,
            published_today=published_today,
            report_today_items=report_today_items,
            report_today_status=report_today.status if report_today is not None else None,
        ),
        sources=[
            DashboardSource(
                key=src.key,
                name=src.name,
                status=src.status,
                enabled=src.enabled,
                last_success_at=src.last_success_at,
                last_error_at=src.last_error_at,
                runs_in_range=run_stats.get(src.id, (0, 0, 0))[0],
                failed_runs_in_range=run_stats.get(src.id, (0, 0, 0))[1],
                items_in_range=item_stats.get(src.id, 0),
            )
            for src in source_rows
        ],
        collection=DashboardCollection(
            runs_24h=runs_24h,
            failed_24h=failed_24h,
            created_24h=created_24h,
            last_run_at=last_run_at,
        ),
    )
