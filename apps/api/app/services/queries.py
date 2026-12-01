from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import Select, Text, cast, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import (
    Agent,
    AIModel,
    Benchmark,
    Category,
    DailyReport,
    DailyReportItem,
    DataSource,
    IntelligenceItem,
    ModelBenchmarkResult,
    Project,
    ProjectAnalysis,
    ProjectRelease,
    ProjectSnapshot,
    RankingDefinition,
    RankingEntry,
)
from app.schemas.public import (
    AgentOut,
    AnalysisOut,
    BenchmarkResultOut,
    CategoryOut,
    DailyReportOut,
    DailyReportSummary,
    DailySection,
    Freshness,
    IntelligenceCard,
    IntelligenceDetail,
    MetricCard,
    MetricPoint,
    MetricSeries,
    ModelDetail,
    ModelOut,
    OverviewOut,
    ProjectCard,
    ProjectDetail,
    RankingEntryOut,
    RankingOut,
    RankingSummary,
    ReleaseOut,
    SourceRef,
    TopicOut,
)
from app.services.avatars import model_avatar, project_avatar
from app.services.normalization import CATEGORY_LABELS

SORT_WHITELIST = {
    "heat": Project.stars_delta_24h.desc(),
    "growth_24h": Project.stars_delta_24h.desc(),
    "growth_7d": Project.stars_delta_7d.desc(),
    "growth_30d": Project.stars_delta_30d.desc(),
    "stars": Project.stars.desc(),
    "updated": Project.last_seen_at.desc(),
    "new": Project.first_seen_at.desc(),
}

PUBLISHED_PROJECT = (Project.content_status == "published", Project.archived.is_(False))
PUBLISHED_ITEM = (IntelligenceItem.status == "published",)


def _source_ref(name: str, url: str | None, observed: datetime | None) -> SourceRef:
    return SourceRef(name=name, url=url or "", observed_at=observed)


def project_card(project: Project, analysis: ProjectAnalysis | None = None, heat: float | None = None) -> ProjectCard:
    return ProjectCard(
        slug=project.slug,
        name=project.name,
        owner=project.owner,
        full_name=project.full_name,
        one_liner_zh=project.one_liner_zh,
        description_zh=project.description_zh,
        category_key=project.category_key,
        primary_language=project.primary_language,
        topics=list(project.topics or []),
        site_topics=list(project.site_topics or []),
        stars=project.stars,
        forks=project.forks,
        stars_delta_24h=project.stars_delta_24h,
        stars_delta_7d=project.stars_delta_7d,
        stars_delta_30d=project.stars_delta_30d,
        created_at_source=project.pushed_at if project.first_seen_at else None,
        license_spdx=project.license_spdx,
        repository_url=project.repository_url,
        homepage_url=project.homepage_url,
        pushed_at=project.pushed_at,
        last_seen_at=project.last_seen_at,
        archived=project.archived,
        heat_score=heat,
        recommendation_label=analysis.recommendation_label if analysis else None,
        avatar_url=project_avatar(project.owner),
    )


def latest_analyses(db: Session, project_ids: list) -> dict:
    """Only analyses whose intelligence item passed human review are public."""
    approved = published_analysis_ids(db, project_ids)
    if not approved:
        return {}
    rows = (
        db.execute(
            select(ProjectAnalysis)
            .where(ProjectAnalysis.project_id.in_(approved))
            .order_by(ProjectAnalysis.created_at.desc())
        )
        .scalars()
        .all()
    )
    out: dict = {}
    for row in rows:
        out.setdefault(row.project_id, row)
    return out


def published_analysis_ids(db: Session, project_ids: list) -> set:
    """AI/rule summaries reach the public site only after a human approved them (PRD §5)."""
    if not project_ids:
        return set()
    rows = db.execute(
        select(IntelligenceItem.entity_id).where(
            IntelligenceItem.entity_type == "project",
            IntelligenceItem.status == "published",
            IntelligenceItem.entity_id.in_(project_ids),
        )
    ).all()
    return {row[0] for row in rows}


def project_query(
    q: str | None = None,
    category: str | None = None,
    language: str | None = None,
    sort: str = "heat",
    new_only: bool = False,
    topic: str | None = None,
) -> Select:
    stmt = select(Project).where(*PUBLISHED_PROJECT)
    if q:
        needle = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Project.name.ilike(needle),
                Project.full_name.ilike(needle),
                Project.description_original.ilike(needle),
                Project.one_liner_zh.ilike(needle),
                cast(Project.topics, Text).ilike(needle),
            )
        )
    if category:
        stmt = stmt.where(Project.category_key == category)
    if topic:
        stmt = stmt.where(cast(Project.site_topics, Text).ilike(f'%"{topic}"%'))
    if language:
        stmt = stmt.where(Project.primary_language == language)
    if new_only:
        stmt = stmt.where(Project.first_seen_at >= datetime.now(UTC) - timedelta(days=30))
    order = SORT_WHITELIST.get(sort, SORT_WHITELIST["heat"])
    return stmt.order_by(order, Project.stars.desc())


def list_projects(db: Session, *, page: int, page_size: int, **filters: Any) -> tuple[list[ProjectCard], int]:
    base = project_query(**filters)
    total = int(db.execute(select(func.count()).select_from(base.subquery())).scalar_one())
    rows = db.execute(base.offset((page - 1) * page_size).limit(page_size)).scalars().all()
    analyses = latest_analyses(db, [p.id for p in rows])
    return [project_card(p, analyses.get(p.id)) for p in rows], total


def get_project(db: Session, slug: str) -> ProjectDetail | None:
    project = db.execute(select(Project).where(Project.slug == slug, *PUBLISHED_PROJECT)).scalar_one_or_none()
    if project is None:
        return None
    analysis = None
    if project.id in published_analysis_ids(db, [project.id]):
        analysis = db.execute(
            select(ProjectAnalysis)
            .where(ProjectAnalysis.project_id == project.id)
            .order_by(ProjectAnalysis.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
    releases = (
        db.execute(
            select(ProjectRelease)
            .where(ProjectRelease.project_id == project.id)
            .order_by(ProjectRelease.published_at.desc().nullslast())
            .limit(5)
        )
        .scalars()
        .all()
    )
    snapshot_count = int(
        db.execute(
            select(func.count()).select_from(ProjectSnapshot).where(ProjectSnapshot.project_id == project.id)
        ).scalar_one()
    )
    risks: list[str] = []
    if project.archived:
        risks.append("仓库已归档，维护可能已停止")
    if project.license_spdx in (None, "NOASSERTION", "OTHER"):
        risks.append("许可证未知或未标准化")
    if project.pushed_at and (datetime.now(UTC) - project.pushed_at) > timedelta(days=180):
        risks.append("超过 180 天没有新的代码推送")
    if snapshot_count < 2:
        risks.append("历史快照不足 2 个，增长趋势暂不可用")
    detail = ProjectDetail(
        **project_card(project, analysis).model_dump(),
        open_issues=project.open_issues,
        description_original=project.description_original,
        first_seen_at=project.first_seen_at,
        snapshot_count=snapshot_count,
        releases=[
            ReleaseOut(
                tag_name=r.tag_name, title=r.title, published_at=r.published_at, html_url=r.html_url
            )
            for r in releases
        ],
        analysis=AnalysisOut(
            summary=analysis.summary,
            problem_solved=analysis.problem_solved,
            key_features=list(analysis.key_features or []),
            target_users=list(analysis.target_users or []),
            strengths=list(analysis.strengths or []),
            limitations=list(analysis.limitations or []),
            recommendation_label=analysis.recommendation_label,
            evidence=[
                SourceRef(
                    name=str(e.get("claim") or "证据"),
                    url=str(e.get("source_url")),
                    observed_at=project.last_seen_at,
                )
                for e in (analysis.evidence or [])
                if e.get("source_url")
            ],
            uncertainties=list(analysis.uncertainties or []),
            confidence=float(analysis.confidence) if analysis.confidence is not None else None,
            model_name=analysis.model_name,
            model_provider=analysis.model_provider,
            one_liner=analysis.one_liner,
            prompt_version=analysis.prompt_version,
            ai_generated=analysis.model_provider != "rule",
        )
        if analysis
        else None,
        evidence=[_source_ref("GitHub", project.repository_url, project.last_seen_at)],
        risks=risks,
    )
    return detail


def project_metrics(db: Session, slug: str, range_key: str = "30d") -> MetricSeries | None:
    project = db.execute(select(Project).where(Project.slug == slug, *PUBLISHED_PROJECT)).scalar_one_or_none()
    if project is None:
        return None
    days = {"7d": 7, "30d": 30, "90d": 90}.get(range_key, 30)
    since = datetime.now(UTC) - timedelta(days=days)
    snapshots = (
        db.execute(
            select(ProjectSnapshot)
            .where(ProjectSnapshot.project_id == project.id, ProjectSnapshot.observed_at >= since)
            .order_by(ProjectSnapshot.observed_at)
        )
        .scalars()
        .all()
    )
    note = None
    if len(snapshots) < 2:
        note = "该区间内快照不足 2 个，曲线仅展示已采集的真实数据点，不补造历史值。"
    return MetricSeries(
        project_slug=project.slug,
        range=range_key,
        points=[
            MetricPoint(observed_at=s.observed_at, stars=s.stars, forks=s.forks) for s in snapshots
        ],
        missing_note=note,
    )


def agent_out(agent: Agent) -> AgentOut:
    return AgentOut(
        slug=agent.slug,
        name=agent.name,
        agent_type=agent.agent_type,
        category=agent.category,
        one_liner_zh=agent.one_liner_zh,
        description_zh=agent.description_zh,
        repository_url=agent.repository_url,
        official_url=agent.official_url,
        underlying_model=agent.underlying_model,
        stars=agent.stars,
        heat_score=float(agent.heat_score) if agent.heat_score is not None else None,
        open_source=agent.open_source,
        tags=list(agent.tags or []),
        first_seen_at=agent.first_seen_at,
        last_seen_at=agent.last_seen_at,
        avatar_url=project_avatar(agent.slug.partition("--")[0]) if "--" in agent.slug else None,
    )


def model_out(model: AIModel) -> ModelOut:
    return ModelOut(
        slug=model.slug,
        display_name=model.display_name,
        provider=model.provider,
        model_family=model.model_family,
        category=model.category,
        open_weights=model.open_weights,
        license_name=model.license_name,
        context_window=model.context_window,
        description_zh=model.description_zh,
        release_date=model.release_date,
        official_url=model.official_url,
        observation_score=float(model.observation_score) if model.observation_score is not None else None,
        downloads=model.downloads,
        likes=model.likes,
        avatar_url=model_avatar(model),
    )


def model_detail(db: Session, slug: str) -> ModelDetail | None:
    model = db.execute(
        select(AIModel).where(AIModel.slug == slug, AIModel.content_status == "published")
    ).scalar_one_or_none()
    if model is None:
        return None
    rows = db.execute(
        select(ModelBenchmarkResult, Benchmark)
        .join(Benchmark, Benchmark.id == ModelBenchmarkResult.benchmark_id)
        .where(ModelBenchmarkResult.model_id == model.id)
        .order_by(ModelBenchmarkResult.evaluated_at.desc())
    ).all()
    return ModelDetail(
        **model_out(model).model_dump(),
        results=[
            BenchmarkResultOut(
                benchmark_key=benchmark.key,
                benchmark_name=benchmark.name,
                publisher=benchmark.publisher,
                methodology_url=benchmark.methodology_url,
                model_version=result.model_version,
                score=float(result.score),
                score_unit=result.score_unit,
                rank=result.rank,
                evaluated_at=result.evaluated_at,
                source_url=result.source_url,
            )
            for result, benchmark in rows
        ],
    )


def intelligence_card(
    item: IntelligenceItem, entity_slug: str | None = None, avatar_url: str | None = None
) -> IntelligenceCard:
    return IntelligenceCard(
        slug=item.slug,
        title=item.title,
        summary=item.summary,
        category=item.category,
        tags=list(item.tags or []),
        item_type=item.item_type,
        why_it_matters=item.why_it_matters,
        ai_generated=item.ai_generated,
        confidence=float(item.confidence) if item.confidence is not None else None,
        published_at=item.published_at,
        source_published_at=item.source_published_at,
        collected_at=item.collected_at,
        source_refs=[SourceRef(**s) for s in (item.source_refs or []) if s.get("url")],
        entity_slug=entity_slug,
        avatar_url=avatar_url,
    )


def entity_icons(db: Session, items: list[IntelligenceItem]) -> dict:
    """Map entity id -> (slug, avatar_url) so list views can show the source icon."""
    project_ids = [i.entity_id for i in items if i.entity_type == "project" and i.entity_id]
    out: dict = {}
    if project_ids:
        rows = db.execute(
            select(Project.id, Project.slug, Project.owner).where(Project.id.in_(project_ids))
        ).all()
        for pid, slug, owner in rows:
            out[pid] = (slug, project_avatar(owner))
    return out


def published_intelligence(
    db: Session,
    *,
    category: str | None = None,
    day: date | None = None,
    item_type: str | None = None,
    q: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[IntelligenceItem], int]:
    stmt = select(IntelligenceItem).where(*PUBLISHED_ITEM)
    if category:
        stmt = stmt.where(IntelligenceItem.category == category)
    if item_type:
        stmt = stmt.where(IntelligenceItem.item_type == item_type)
    if day:
        start = datetime.combine(day, datetime.min.time(), tzinfo=UTC)
        stmt = stmt.where(IntelligenceItem.published_at >= start, IntelligenceItem.published_at < start + timedelta(days=1))
    if q:
        needle = f"%{q}%"
        stmt = stmt.where(or_(IntelligenceItem.title.ilike(needle), IntelligenceItem.summary.ilike(needle)))
    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    rows = (
        db.execute(stmt.order_by(IntelligenceItem.published_at.desc().nullslast()).offset(offset).limit(limit))
        .scalars()
        .all()
    )
    return rows, total


def intelligence_detail(db: Session, slug: str) -> IntelligenceDetail | None:
    item = db.execute(
        select(IntelligenceItem).where(IntelligenceItem.slug == slug, *PUBLISHED_ITEM)
    ).scalar_one_or_none()
    if item is None:
        return None
    icons = entity_icons(db, [item])
    slug, avatar = icons.get(item.entity_id, (None, None))
    card = intelligence_card(item, slug, avatar)
    return IntelligenceDetail(**card.model_dump(), body_md=item.body_md)


def ranking_out(db: Session, definition: RankingDefinition, period: str | None = None) -> RankingOut:
    entries = (
        db.execute(
            select(RankingEntry)
            .where(RankingEntry.ranking_id == definition.id)
            .order_by(RankingEntry.rank)
            .limit(50)
        )
        .scalars()
        .all()
    )
    all_entries = db.execute(select(RankingEntry).where(RankingEntry.ranking_id == definition.id)).scalars().all()
    project_ids = [e.entity_id for e in entries if e.entity_type == "project"]
    agent_ids = [e.entity_id for e in entries if e.entity_type == "agent"]
    model_ids = [e.entity_id for e in entries if e.entity_type == "model"]
    projects = {p.id: p for p in db.execute(select(Project).where(Project.id.in_(project_ids))).scalars().all()} if project_ids else {}
    agents = {a.id: a for a in db.execute(select(Agent).where(Agent.id.in_(agent_ids))).scalars().all()} if agent_ids else {}
    models = {m.id: m for m in db.execute(select(AIModel).where(AIModel.id.in_(model_ids))).scalars().all()} if model_ids else {}

    out_entries: list[RankingEntryOut] = []
    for entry in entries:
        if entry.entity_type == "project":
            entity = projects.get(entry.entity_id)
            if entity is None:
                continue
            metric, delta, subtitle = entity.stars, entity.stars_delta_24h, f"{entity.owner}"
            label = "Star"
        elif entry.entity_type == "agent":
            entity = agents.get(entry.entity_id)
            if entity is None:
                continue
            metric, delta, subtitle = entity.stars, None, "社区关注度"
            label = "Star"
        else:
            entity = models.get(entry.entity_id)
            if entity is None:
                continue
            metric = float(entry.score)
            delta = None
            subtitle = entity.provider
            label = "观察分"
        out_entries.append(
            RankingEntryOut(
                rank=entry.rank,
                score=float(entry.score),
                score_breakdown={k: float(v) for k, v in (entry.score_breakdown or {}).items()},
                entity_type=entry.entity_type,
                slug=entity.slug,
                name=entity.name if entry.entity_type != "model" else entity.display_name,
                subtitle=subtitle,
                metric_label=label,
                metric_value=float(metric) if metric is not None else None,
                delta=float(delta) if delta is not None else None,
                trend="up" if (delta or 0) > 0 else ("down" if (delta or 0) < 0 else "flat"),
                avatar_url=(
                    project_avatar(entity.owner)
                    if entry.entity_type == "project"
                    else project_avatar(entity.slug.partition("--")[0])
                    if entry.entity_type == "agent"
                    else model_avatar(entity)
                ),
            )
        )
    latest = all_entries[0] if all_entries else None
    return RankingOut(
        key=definition.key,
        name=definition.name,
        entity_type=definition.entity_type,
        window_key=definition.window_key,
        methodology_version=definition.methodology_version,
        description=definition.description,
        weights={k: float(v) for k, v in (definition.weights or {}).items()},
        calculated_at=latest.calculated_at if latest else None,
        window_start=latest.window_start if latest else None,
        window_end=latest.window_end if latest else None,
        coverage_note="候选集为本平台已采集并发布的实体，缺失指标已从权重中剔除并重新归一化。",
        entries=out_entries,
    )


def ranking_summaries(db: Session) -> list[RankingSummary]:
    order = [
        "github_24h",
        "github_weekly",
        "github_rising",
        "github_stars",
        "agent_attention",
        "model_observation",
    ]
    definitions = (
        db.execute(select(RankingDefinition).where(RankingDefinition.enabled.is_(True)))
        .scalars()
        .all()
    )
    definitions.sort(key=lambda d: order.index(d.key) if d.key in order else len(order))
    out = []
    for definition in definitions:
        latest = db.execute(
            select(func.max(RankingEntry.calculated_at)).where(RankingEntry.ranking_id == definition.id)
        ).scalar_one()
        out.append(
            RankingSummary(
                key=definition.key,
                name=definition.name,
                entity_type=definition.entity_type,
                window_key=definition.window_key,
                calculated_at=latest,
            )
        )
    return out


def daily_report(db: Session, report_date: date | None) -> DailyReportOut | None:
    stmt = select(DailyReport).where(DailyReport.status == "published")
    if report_date:
        stmt = stmt.where(DailyReport.report_date == report_date)
    report = db.execute(stmt.order_by(DailyReport.report_date.desc()).limit(1)).scalar_one_or_none()
    if report is None:
        return None
    rows = db.execute(
        select(DailyReportItem, IntelligenceItem)
        .join(IntelligenceItem, IntelligenceItem.id == DailyReportItem.item_id)
        .where(DailyReportItem.report_id == report.id, *PUBLISHED_ITEM)
        .order_by(DailyReportItem.sort_order)
    ).all()
    icons = entity_icons(db, [item for _, item in rows])
    sections: dict[str, DailySection] = {}
    for link, item in rows:
        section_key = link.section_key
        section = sections.get(section_key)
        if section is None:
            from app.services.ingestion.pipeline import section_for

            section = DailySection(section_key=section_key, title=section_for(item.item_type), items=[])
            sections[section_key] = section
        slug, avatar = icons.get(item.entity_id, (None, None))
        section.items.append(intelligence_card(item, slug, avatar))
    return DailyReportOut(
        report_date=report.report_date,
        timezone=report.timezone,
        title=report.title,
        intro=report.intro,
        highlights=list(report.highlights or []),
        stats=dict(report.stats or {}),
        status=report.status,
        published_at=report.published_at,
        generated_at=report.generated_at,
        sections=list(sections.values()),
    )


def daily_report_list(db: Session, limit: int = 30) -> list[DailyReportSummary]:
    rows = (
        db.execute(
            select(DailyReport)
            .where(DailyReport.status == "published")
            .order_by(DailyReport.report_date.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return [
        DailyReportSummary(
            report_date=r.report_date, title=r.title, status=r.status, published_at=r.published_at
        )
        for r in rows
    ]


def topics(db: Session) -> list[TopicOut]:
    from app.schemas.public import TopicOut
    from app.services.normalization import SITE_TOPICS

    counts: dict[str, int] = {}
    for (site_topics,) in db.execute(select(Project.site_topics).where(*PUBLISHED_PROJECT)).all():
        for key in site_topics or []:
            counts[key] = counts.get(key, 0) + 1
    return [
        TopicOut(key=key, name_zh=name, description=desc, count=counts.get(key, 0))
        for key, name, desc, _keywords in SITE_TOPICS
    ]


def categories(db: Session) -> list[CategoryOut]:
    rows = db.execute(select(Category).order_by(Category.sort_order, Category.key)).scalars().all()
    counts = dict(
        db.execute(
            select(Project.category_key, func.count())
            .where(*PUBLISHED_PROJECT)
            .group_by(Project.category_key)
        ).all()
    )
    return [
        CategoryOut(
            key=c.key,
            name_zh=c.name_zh,
            name_en=c.name_en,
            description=c.description,
            icon=c.icon,
            count=int(counts.get(c.key, 0)),
        )
        for c in rows
    ]


def overview(db: Session) -> OverviewOut:
    now = datetime.now(UTC)
    report = db.execute(
        select(DailyReport)
        .where(DailyReport.status == "published")
        .order_by(DailyReport.report_date.desc())
        .limit(1)
    ).scalar_one_or_none()

    projects_total = int(
        db.execute(select(func.count()).select_from(Project).where(*PUBLISHED_PROJECT)).scalar_one()
    )
    projects_new = int(
        db.execute(
            select(func.count())
            .select_from(Project)
            .where(*PUBLISHED_PROJECT, Project.first_seen_at >= now - timedelta(days=30))
        ).scalar_one()
    )
    new_stars = int(
        db.execute(
            select(func.coalesce(func.sum(Project.stars_delta_24h), 0)).where(*PUBLISHED_PROJECT)
        ).scalar_one()
    )
    models_new = int(
        db.execute(
            select(func.count()).select_from(AIModel).where(AIModel.content_status == "published")
        ).scalar_one()
    )
    agents_total = int(
        db.execute(select(func.count()).select_from(Agent).where(Agent.status == "published")).scalar_one()
    )

    metrics = [
        MetricCard(label="已收录项目", value=projects_total, delta_pct=None, window="全量", updated_at=now),
        MetricCard(label="近 30 天新收录", value=projects_new, delta_pct=None, window="30 天", updated_at=now),
        MetricCard(label="今日 Star 增量", value=new_stars, delta_pct=None, window="24 小时快照差", updated_at=now),
        MetricCard(label="模型收录", value=models_new, delta_pct=None, window="全量", updated_at=now),
        MetricCard(label="Agent 收录", value=agents_total, delta_pct=None, window="全量", updated_at=now),
    ]

    # Chinese-first highlights: approved project drafts, ordered by today's growth.
    highlight_rows = (
        db.execute(
            select(IntelligenceItem)
            .where(*PUBLISHED_ITEM, IntelligenceItem.entity_type == "project")
            .order_by(IntelligenceItem.published_at.desc().nullslast())
            .limit(12)
        )
        .scalars()
        .all()
    )
    highlight_projects: list[Project] = []
    for item in highlight_rows:
        project = db.get(Project, item.entity_id) if item.entity_id else None
        if project is not None:
            highlight_projects.append(project)
    highlight_projects.sort(key=lambda p: (-p.stars_delta_24h, -p.stars))
    highlight_projects = highlight_projects[:6]
    highlight_analyses = latest_analyses(db, [p.id for p in highlight_projects])
    highlights = [project_card(p, highlight_analyses.get(p.id)) for p in highlight_projects]

    trending = (
        db.execute(
            select(Project).where(*PUBLISHED_PROJECT).order_by(Project.stars_delta_24h.desc(), Project.stars.desc()).limit(6)
        )
        .scalars()
        .all()
    )
    # Six rows, not four: the timeline column next to it wraps to two lines per
    # entry, so four rows left a visible blank block under this panel.
    newest = (
        db.execute(
            select(Project).where(*PUBLISHED_PROJECT).order_by(Project.first_seen_at.desc(), Project.stars.desc()).limit(6)
        )
        .scalars()
        .all()
    )
    analyses = latest_analyses(db, [p.id for p in trending + newest])
    agent_moves = (
        db.execute(select(Agent).where(Agent.status == "published").order_by(Agent.stars.desc()).limit(4))
        .scalars()
        .all()
    )
    model_moves = (
        db.execute(
            select(AIModel)
            .where(AIModel.content_status == "published")
            .order_by(AIModel.likes.desc().nullslast())
            .limit(4)
        )
        .scalars()
        .all()
    )
    rankings: list[RankingOut] = []
    for key in ("github_24h", "github_stars", "agent_attention", "model_observation"):
        definition = db.execute(select(RankingDefinition).where(RankingDefinition.key == key)).scalar_one_or_none()
        if definition:
            rankings.append(ranking_out(db, definition))

    timeline_rows, _ = published_intelligence(db, limit=5)
    timeline_icons = entity_icons(db, timeline_rows)
    sources_total = int(db.execute(select(func.count()).select_from(DataSource)).scalar_one())
    sources_healthy = int(
        db.execute(
            select(func.count()).select_from(DataSource).where(DataSource.status != "degraded")
        ).scalar_one()
    )
    published_intelligence_count = int(
        db.execute(select(func.count()).select_from(IntelligenceItem).where(*PUBLISHED_ITEM)).scalar_one()
    )
    return OverviewOut(
        report_date=report.report_date if report else None,
        report_title=report.title if report else None,
        updated_at=now,
        freshness=Freshness(
            sources_total=sources_total,
            sources_healthy=sources_healthy,
            last_collected_at=db.execute(select(func.max(DataSource.last_success_at))).scalar_one(),
            published_intelligence=published_intelligence_count,
            window_note="24 小时为滚动窗口；日报窗口为北京时间自然日 00:00–24:00。",
        ),
        metrics=metrics,
        highlights=highlights,
        trending_projects=[project_card(p, analyses.get(p.id)) for p in trending],
        new_projects=[project_card(p, analyses.get(p.id)) for p in newest],
        agent_moves=[agent_out(a) for a in agent_moves],
        model_moves=[model_out(m) for m in model_moves],
        rankings=rankings,
        timeline=[intelligence_card(i, *timeline_icons.get(i.entity_id, (None, None))) for i in timeline_rows],
        categories=categories(db),
    )


def trend_series(db: Session, range_key: str = "24h") -> dict:
    """Real activity counts per category over the requested window.

    Buckets come from `intelligence_items.collected_at`; nothing is interpolated or smoothed.
    """
    now = datetime.now(UTC)
    if range_key == "24h":
        start, step, fmt = now - timedelta(hours=24), timedelta(hours=4), "%H:%M"
        buckets = 6
    elif range_key == "7d":
        start, step, fmt = now - timedelta(days=7), timedelta(days=1), "%m-%d"
        buckets = 7
    else:
        start, step, fmt = now - timedelta(days=30), timedelta(days=5), "%m-%d"
        buckets = 6
    rows = (
        db.execute(
            select(IntelligenceItem.category, IntelligenceItem.collected_at).where(
                IntelligenceItem.collected_at >= start
            )
        )
        .all()
    )
    labels: list[str] = []
    edges: list[datetime] = []
    cursor = start
    for _ in range(buckets):
        labels.append(cursor.astimezone(ZoneInfo("Asia/Shanghai")).strftime(fmt))
        edges.append(cursor)
        cursor += step
    categories = ["ai_agent", "llm", "developer_tools", "testing"]
    series = {key: [0] * buckets for key in categories}
    for category, collected in rows:
        if category not in series:
            continue
        idx = 0
        for i, edge in enumerate(edges):
            if collected >= edge:
                idx = i
        series[category][idx] += 1
    return {
        "range": range_key,
        "bucket_seconds": int(step.total_seconds()),
        "labels": labels,
        "series": [
            {"key": key, "name": CATEGORY_LABELS.get(key, key), "values": series[key]}
            for key in categories
        ],
        "note": "按采集时间统计的已发布情报数量，不是来源事件量，也不代表热度排名。",
    }


def topic_showcase(db: Session, key: str, limit: int = 6) -> list[ProjectCard]:
    """Top projects inside a topic, used by the topic hub tiles and the detail sidebar."""
    rows = (
        db.execute(
            select(Project)
            .where(*PUBLISHED_PROJECT, cast(Project.site_topics, Text).ilike(f'%"{key}"%'))
            .order_by(Project.stars_delta_24h.desc(), Project.stars.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    analyses = latest_analyses(db, [p.id for p in rows])
    return [project_card(p, analyses.get(p.id)) for p in rows]


def compare_projects(db: Session, slugs: list[str]) -> list[ProjectCard]:
    """Side-by-side comparison rows for up to four published projects."""
    if not slugs:
        return []
    rows = (
        db.execute(select(Project).where(Project.slug.in_(slugs[:4]), *PUBLISHED_PROJECT))
        .scalars()
        .all()
    )
    analyses = latest_analyses(db, [p.id for p in rows])
    order = {slug: index for index, slug in enumerate(slugs)}
    rows.sort(key=lambda p: order.get(p.slug, 99))
    return [project_card(p, analyses.get(p.id)) for p in rows]


def benchmark_leaderboard(db: Session, key: str) -> dict | None:
    """Original-publisher leaderboard: one row per model run, grouped by agent configuration."""
    benchmark = db.execute(select(Benchmark).where(Benchmark.key == key)).scalar_one_or_none()
    if benchmark is None:
        return None
    rows = db.execute(
        select(ModelBenchmarkResult, AIModel)
        .join(AIModel, AIModel.id == ModelBenchmarkResult.model_id)
        .where(ModelBenchmarkResult.benchmark_id == benchmark.id)
        .order_by(ModelBenchmarkResult.model_version, ModelBenchmarkResult.rank.nullslast())
    ).all()
    groups: dict[str, list[dict]] = {}
    for result, model in rows:
        groups.setdefault(result.model_version, []).append(
            {
                "rank": result.rank,
                "slug": model.slug,
                "name": model.display_name,
                "provider": model.provider,
                "score": float(result.score),
                "score_unit": result.score_unit,
                "model_version": result.model_version,
                "evaluated_at": result.evaluated_at.isoformat(),
                "source_url": result.source_url,
                "cost_usd": (result.source_snapshot or {}).get("total_cost_usd"),
                "reasoning_effort": (result.source_snapshot or {}).get("reasoning_effort"),
            }
        )
    latest = max((r.evaluated_at for r, _ in rows), default=None)
    return {
        "key": benchmark.key,
        "name": benchmark.name,
        "publisher": benchmark.publisher,
        "domain": benchmark.domain,
        "methodology_url": benchmark.methodology_url,
        "description": benchmark.description,
        "score_unit": rows[0][0].score_unit if rows else "score",
        "calculated_at": latest.isoformat() if latest else None,
        "groups": [
            {"model_version": version, "entries": entries}
            for version, entries in groups.items()
            if entries
        ],
        "note": "仅在同一 benchmark 与同一 agent 配置内排序；不同配置的结果不可直接横向比较。",
    }
