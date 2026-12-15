from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    PrimaryKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class DataSource(Base, TimestampMixin):
    __tablename__ = "data_sources"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    key: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    base_url: Mapped[str | None] = mapped_column(Text)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False, default="api")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    config: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    rate_limit_state: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="idle")
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)


class RawItem(Base, TimestampMixin):
    __tablename__ = "raw_items"
    __table_args__ = (UniqueConstraint("source_id", "external_id", name="uq_raw_items_source_external"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    item_type: Mapped[str] = mapped_column(String(50), nullable=False, default="repository")
    canonical_url: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    processing_status: Mapped[str] = mapped_column(String(30), nullable=False, default="new")


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name_zh: Mapped[str] = mapped_column(String(100), nullable=False)
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    icon: Mapped[str | None] = mapped_column(String(60))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Project(Base, TimestampMixin):
    __tablename__ = "projects"
    __table_args__ = (
        Index("ix_projects_category_first_seen", "category_key", "first_seen_at"),
        Index("ix_projects_status_last_seen", "content_status", "last_seen_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("data_sources.id"))
    external_id: Mapped[str | None] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    owner: Mapped[str] = mapped_column(String(255), nullable=False)
    description_original: Mapped[str | None] = mapped_column(Text)
    description_zh: Mapped[str | None] = mapped_column(Text)
    one_liner_zh: Mapped[str | None] = mapped_column(String(200))
    # When the polish run last rewrote the Chinese copy. Null means "not yet";
    # a re-run only touches those unless it is explicitly forced.
    copy_polished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    # The owner's real avatar, straight from the GitHub API payload. The
    # login-based CDN path (avatars.githubusercontent.com/<login>) answers with a
    # blank placeholder for accounts without a custom image, which looks like a
    # broken icon; the API URL carries the numeric id and always resolves.
    owner_avatar_url: Mapped[str | None] = mapped_column(Text)
    description_en: Mapped[str | None] = mapped_column(Text)
    one_liner_en: Mapped[str | None] = mapped_column(String(200))
    homepage_url: Mapped[str | None] = mapped_column(Text)
    repository_url: Mapped[str] = mapped_column(Text, nullable=False)
    license_spdx: Mapped[str | None] = mapped_column(String(100))
    primary_language: Mapped[str | None] = mapped_column(String(100))
    topics: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    site_topics: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    category_key: Mapped[str | None] = mapped_column(String(80))
    stars: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    forks: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    open_issues: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    stars_delta_24h: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stars_delta_7d: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stars_delta_30d: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    activity_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quality_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    has_readme: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    pushed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    content_status: Mapped[str] = mapped_column(String(30), nullable=False, default="published")
    editorial_note: Mapped[str | None] = mapped_column(Text)

    snapshots: Mapped[list[ProjectSnapshot]] = relationship(
        back_populates="project", order_by="ProjectSnapshot.observed_at", cascade="all, delete-orphan"
    )
    releases: Mapped[list[ProjectRelease]] = relationship(back_populates="project", cascade="all, delete-orphan")


class ProjectSnapshot(Base):
    __tablename__ = "project_snapshots"
    __table_args__ = (UniqueConstraint("project_id", "observed_at", name="uq_project_snapshot_time"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    stars: Mapped[int] = mapped_column(BigInteger, nullable=False)
    forks: Mapped[int] = mapped_column(BigInteger, nullable=False)
    open_issues: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    watchers: Mapped[int | None] = mapped_column(BigInteger)
    pushed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    project: Mapped[Project] = relationship(back_populates="snapshots")


class ProjectRelease(Base):
    __tablename__ = "project_releases"
    __table_args__ = (UniqueConstraint("project_id", "external_id", name="uq_project_release"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    tag_name: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str | None] = mapped_column(Text)
    body: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    html_url: Mapped[str | None] = mapped_column(Text)

    project: Mapped[Project] = relationship(back_populates="releases")


class ProjectAnalysis(Base):
    __tablename__ = "project_analyses"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="zh-CN")
    prompt_version: Mapped[str] = mapped_column(String(50), nullable=False, default="v1")
    model_provider: Mapped[str] = mapped_column(String(80), nullable=False, default="rule")
    model_name: Mapped[str] = mapped_column(String(120), nullable=False, default="rule-based")
    one_liner: Mapped[str | None] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    problem_solved: Mapped[str | None] = mapped_column(Text)
    key_features: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    target_users: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    strengths: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    limitations: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    recommendation_label: Mapped[str | None] = mapped_column(String(40))
    evidence: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    uncertainties: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 4))
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AIModel(Base, TimestampMixin):
    __tablename__ = "models"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    provider: Mapped[str] = mapped_column(String(120), nullable=False)
    model_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    release_date: Mapped[date | None] = mapped_column(Date)
    model_family: Mapped[str | None] = mapped_column(String(120))
    open_weights: Mapped[bool | None] = mapped_column(Boolean)
    license_name: Mapped[str | None] = mapped_column(String(255))
    official_url: Mapped[str | None] = mapped_column(Text)
    model_card_url: Mapped[str | None] = mapped_column(Text)
    avatar_url: Mapped[str | None] = mapped_column(Text)
    description_zh: Mapped[str | None] = mapped_column(Text)
    description_en: Mapped[str | None] = mapped_column(Text)
    context_window: Mapped[int | None] = mapped_column(Integer)
    category: Mapped[str] = mapped_column(String(60), nullable=False, default="general")
    observation_score: Mapped[float | None] = mapped_column(Numeric(6, 2))
    downloads: Mapped[int | None] = mapped_column(BigInteger)
    likes: Mapped[int | None] = mapped_column(BigInteger)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    content_status: Mapped[str] = mapped_column(String(30), nullable=False, default="published")

    results: Mapped[list[ModelBenchmarkResult]] = relationship(back_populates="model", cascade="all, delete-orphan")


class Benchmark(Base, TimestampMixin):
    __tablename__ = "benchmarks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[str] = mapped_column(String(100), nullable=False)
    publisher: Mapped[str] = mapped_column(String(255), nullable=False)
    methodology_url: Mapped[str | None] = mapped_column(Text)
    score_direction: Mapped[str] = mapped_column(String(20), nullable=False, default="higher")
    description: Mapped[str | None] = mapped_column(Text)


class ModelBenchmarkResult(Base):
    __tablename__ = "model_benchmark_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    model_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("models.id"), nullable=False)
    benchmark_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("benchmarks.id"), nullable=False)
    model_version: Mapped[str] = mapped_column(String(255), nullable=False)
    score: Mapped[float] = mapped_column(Numeric(14, 6), nullable=False)
    score_unit: Mapped[str] = mapped_column(String(50), nullable=False, default="score")
    rank: Mapped[int | None] = mapped_column(Integer)
    sample_size: Mapped[int | None] = mapped_column(Integer)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    source_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    model: Mapped[AIModel] = relationship(back_populates="results")
    benchmark: Mapped[Benchmark] = relationship()


class Agent(Base, TimestampMixin):
    __tablename__ = "agents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    agent_type: Mapped[str] = mapped_column(String(80), nullable=False, default="coding-agent")
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="coding")
    repository_url: Mapped[str | None] = mapped_column(Text)
    official_url: Mapped[str | None] = mapped_column(Text)
    underlying_model: Mapped[str | None] = mapped_column(Text)
    description_zh: Mapped[str | None] = mapped_column(Text)
    one_liner_zh: Mapped[str | None] = mapped_column(String(200))
    description_en: Mapped[str | None] = mapped_column(Text)
    one_liner_en: Mapped[str | None] = mapped_column(String(200))
    stars: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    heat_score: Mapped[float | None] = mapped_column(Numeric(6, 2))
    open_source: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    tags: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="published")

    evaluations: Mapped[list[AgentEvaluation]] = relationship(back_populates="agent", cascade="all, delete-orphan")


class AgentEvaluation(Base):
    __tablename__ = "agent_evaluations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    agent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agents.id"), nullable=False)
    benchmark_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("benchmarks.id"), nullable=False)
    agent_version: Mapped[str] = mapped_column(String(255), nullable=False)
    model_version: Mapped[str | None] = mapped_column(String(255))
    score: Mapped[float] = mapped_column(Numeric(14, 6), nullable=False)
    success_rate: Mapped[float | None] = mapped_column(Numeric(8, 5))
    cost_usd: Mapped[float | None] = mapped_column(Numeric(14, 6))
    latency_ms: Mapped[float | None] = mapped_column(Numeric(14, 3))
    environment: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    reproducible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    agent: Mapped[Agent] = relationship(back_populates="evaluations")
    benchmark: Mapped[Benchmark] = relationship()


class Article(Base, TimestampMixin):
    __tablename__ = "articles"
    __table_args__ = (UniqueConstraint("source_id", "external_id", name="uq_article_source_external"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    title_original: Mapped[str] = mapped_column(Text, nullable=False)
    title_zh: Mapped[str | None] = mapped_column(Text)
    summary_zh: Mapped[str | None] = mapped_column(Text)
    canonical_url: Mapped[str] = mapped_column(Text, nullable=False)
    author: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    category_key: Mapped[str] = mapped_column(String(80), nullable=False, default="developer_tools")
    score: Mapped[int | None] = mapped_column(Integer)
    comments: Mapped[int | None] = mapped_column(Integer)
    content_status: Mapped[str] = mapped_column(String(30), nullable=False, default="published")


class IntelligenceItem(Base, TimestampMixin):
    __tablename__ = "intelligence_items"
    __table_args__ = (Index("ix_intelligence_status_published", "status", "published_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    # English twins, written at collection time so the English page never shows
    # a Chinese body under an English heading.
    title_en: Mapped[str | None] = mapped_column(String(300))
    summary_en: Mapped[str | None] = mapped_column(Text)
    body_md: Mapped[str | None] = mapped_column(Text)
    body_md_en: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    tags: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    why_it_matters: Mapped[str | None] = mapped_column(Text)
    item_type: Mapped[str] = mapped_column(String(40), nullable=False, default="project")
    entity_type: Mapped[str | None] = mapped_column(String(40))
    entity_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    source_refs: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    ai_generated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 4))
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="in_review")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    reject_reason: Mapped[str | None] = mapped_column(Text)


class DailyReport(Base, TimestampMixin):
    __tablename__ = "daily_reports"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    report_date: Mapped[date] = mapped_column(Date, unique=True, nullable=False)
    timezone: Mapped[str] = mapped_column(String(50), nullable=False, default="Asia/Shanghai")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    intro: Mapped[str | None] = mapped_column(Text)
    title_en: Mapped[str | None] = mapped_column(String(255))
    intro_en: Mapped[str | None] = mapped_column(Text)
    highlights: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    stats: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    items: Mapped[list[DailyReportItem]] = relationship(back_populates="report", cascade="all, delete-orphan")


class DailyReportItem(Base):
    __tablename__ = "daily_report_items"
    __table_args__ = (PrimaryKeyConstraint("report_id", "item_type", "item_id"),)

    report_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("daily_reports.id"), nullable=False)
    item_type: Mapped[str] = mapped_column(String(30), nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    section_key: Mapped[str] = mapped_column(String(80), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    editorial_note: Mapped[str | None] = mapped_column(Text)

    report: Mapped[DailyReport] = relationship(back_populates="items")


class RankingDefinition(Base, TimestampMixin):
    __tablename__ = "ranking_definitions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    window_key: Mapped[str] = mapped_column(String(30), nullable=False, default="24h")
    methodology_version: Mapped[str] = mapped_column(String(50), nullable=False, default="v1")
    weights: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    description: Mapped[str | None] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class RankingEntry(Base):
    __tablename__ = "ranking_entries"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ranking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ranking_definitions.id"), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)
    score_breakdown: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    methodology_version: Mapped[str] = mapped_column(String(50), nullable=False, default="v1")

    ranking: Mapped[RankingDefinition] = relationship()


class AdminUser(Base):
    __tablename__ = "admin_users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, default="管理员")
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, default="admin")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AdminSession(Base):
    __tablename__ = "admin_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("admin_users.id"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    csrf_token: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ReviewAction(Base):
    __tablename__ = "review_actions"
    __table_args__ = (Index("ix_review_actions_target", "target_type", "target_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    admin_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("admin_users.id"))
    target_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    before_data: Mapped[dict | None] = mapped_column(JSONB)
    after_data: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class PageView(Base):
    """One public page render, aggregated per day and path.

    Stored per (day, path, visitor_hash) so "how many people visited today" is a
    count of distinct visitors, not a count of requests. The hash is a salted
    digest of IP + UA: it cannot be reversed, and it rotates daily.
    """

    __tablename__ = "page_views"
    __table_args__ = (
        Index("ix_page_views_day_path", "view_date", "path"),
        UniqueConstraint("view_date", "path", "visitor_hash", name="uq_page_views_visitor"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    view_date: Mapped[date] = mapped_column(Date, nullable=False)
    path: Mapped[str] = mapped_column(String(300), nullable=False)
    visitor_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    # Who, and whether it was a person. The hash answers "how many"; these
    # answer "was this real", which is the question an operator actually asks.
    ip: Mapped[str | None] = mapped_column(String(64), index=True)
    user_agent: Mapped[str | None] = mapped_column(Text)
    is_bot: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    bot_reason: Mapped[str | None] = mapped_column(String(120))
    country: Mapped[str | None] = mapped_column(String(8))
    hits: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Submission(Base):
    """A visitor-suggested repository, waiting for an operator to triage it.

    Kept separate from `projects`: nothing here is published, and the row records
    the submitter's own words so an operator can judge the suggestion.
    """

    __tablename__ = "submissions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    repo_url: Mapped[str] = mapped_column(String(300), nullable=False)
    repo_full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    submitter_ip: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Feedback(Base):
    """A visitor's message to the operators: a correction, a complaint, a request.

    Separate from `submissions`, which only accepts a GitHub repo to add. This
    table holds free text, so it carries a category and the page it came from;
    without the page an operator cannot tell what "the number is wrong" refers to.
    """

    __tablename__ = "feedback"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    category: Mapped[str] = mapped_column(String(30), nullable=False, default="other")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    # Where the reader was when they wrote it; the URL of the page, not a referrer.
    page_path: Mapped[str | None] = mapped_column(String(300))
    contact: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    submitter_ip: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CollectionRun(Base):
    __tablename__ = "collection_runs"
    __table_args__ = (Index("ix_collection_runs_source_started", "source_id", "started_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="queued")
    trigger: Mapped[str] = mapped_column(String(30), nullable=False, default="schedule")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    read_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_summary: Mapped[str | None] = mapped_column(Text)
    cursor: Mapped[str | None] = mapped_column(Text)


class TranslationCache(Base):
    """English source text -> Chinese rendering, so a rerun costs nothing.

    Descriptions repeat across collection runs and across projects that share a
    boilerplate README line, so the cache is keyed by the text itself rather than
    by project id.
    """

    __tablename__ = "translation_cache"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    source_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    source_text: Mapped[str] = mapped_column(Text, nullable=False)
    target_text: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False, default="mymemory")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ModelPrice(Base, TimestampMixin):
    """Per-million-token list price for one model at one provider.

    Prices come from the LiteLLM community price catalogue, which tracks the
    providers' own published rates. They are list prices, not negotiated ones,
    and a model can appear under several providers at different rates -- that
    spread is the point of the board.
    """

    __tablename__ = "model_prices"
    __table_args__ = (
        UniqueConstraint("model_key", "provider", name="uq_model_prices_key_provider"),
        Index("ix_model_prices_input_cost", "input_cost_per_million"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    model_key: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    # USD per one million tokens, derived from the per-token figure on ingest.
    input_cost_per_million: Mapped[float] = mapped_column(Numeric(12, 4), nullable=False)
    output_cost_per_million: Mapped[float] = mapped_column(Numeric(12, 4), nullable=False)
    # Blended cost of a 3:1 input:output mix, the usual chatbot workload shape.
    blended_cost_per_million: Mapped[float] = mapped_column(Numeric(12, 4), nullable=False)
    context_window: Mapped[int | None] = mapped_column(Integer)
    max_output_tokens: Mapped[int | None] = mapped_column(Integer)
    supports_function_calling: Mapped[bool | None] = mapped_column(Boolean)
    supports_vision: Mapped[bool | None] = mapped_column(Boolean)
    source: Mapped[str | None] = mapped_column(Text)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ProjectAnalysisLong(Base, TimestampMixin):
    """Deep, LLM-written analysis shown on the project detail page.

    Kept separate from ProjectAnalysis so the cheap rule-based row stays the
    fallback and the expensive row can be regenerated on its own schedule.
    """

    __tablename__ = "project_analysis_long"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"), nullable=False, unique=True)
    positioning: Mapped[str | None] = mapped_column(Text)
    problem_solved: Mapped[str | None] = mapped_column(Text)
    # How it works, in the author's terms: architecture, main components.
    how_it_works: Mapped[str | None] = mapped_column(Text)
    key_features: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    # [{title, body}] -- concrete usage walkthroughs, not tag echoes.
    use_cases: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    target_users: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    strengths: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    limitations: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    # What a reader should check before adopting: licence, maturity, maintenance.
    adoption_notes: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    getting_started: Mapped[str | None] = mapped_column(Text)
    model_provider: Mapped[str] = mapped_column(String(80), nullable=False, default="rule")
    model_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    prompt_version: Mapped[str] = mapped_column(String(50), nullable=False, default="v2")
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CodingPlan(Base, TimestampMixin):
    """One subscription tier from one vendor, priced per month.

    Separate from ModelPrice: a plan is a bundled allowance sold for a flat fee,
    not a per-token rate, so the two boards answer different questions and must
    not be merged into one ranking.
    """

    __tablename__ = "coding_plans"
    __table_args__ = (
        UniqueConstraint("vendor_id", "plan_key", name="uq_coding_plans_vendor_plan"),
        Index("ix_coding_plans_price", "price_usd"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    vendor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    vendor_name: Mapped[str] = mapped_column(String(160), nullable=False)
    plan_key: Mapped[str] = mapped_column(String(160), nullable=False)
    plan_name: Mapped[str] = mapped_column(String(160), nullable=False)
    # "global" or "cn": the same vendor often sells different tiers per region.
    region: Mapped[str] = mapped_column(String(20), nullable=False, default="global")
    category: Mapped[str | None] = mapped_column(String(120))
    price_usd: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    # Set when the vendor bills in CNY; price_usd is the converted figure.
    price_original: Mapped[str | None] = mapped_column(String(80))
    billing: Mapped[str | None] = mapped_column(String(40))
    included: Mapped[str | None] = mapped_column(Text)
    limits: Mapped[str | None] = mapped_column(Text)
    overage: Mapped[str | None] = mapped_column(Text)
    reset: Mapped[str | None] = mapped_column(String(120))
    notes: Mapped[str | None] = mapped_column(Text)
    free_tier: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Everything below comes from the vendor's own page, so a row is checkable.
    source_url: Mapped[str | None] = mapped_column(Text)
    # Host of the vendor's own pricing page; the UI derives its icon from it.
    vendor_domain: Mapped[str | None] = mapped_column(String(160))
    verified_at: Mapped[date | None] = mapped_column(Date)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SiteLike(Base):
    """One person's upvote for the site, keyed so it can only count once.

    There is no account system, so identity is a signed cookie the server
    issues plus the request fingerprint. The cookie is what makes the vote
    survive a refresh; the fingerprint is what stops a client from minting a
    new cookie per click. Both are stored, so a suspicious count can be audited
    instead of guessed at.

    `voter_key` is the uniqueness anchor: one row per person, ever. A user who
    clears cookies gets a new key but the same fingerprint, and the fingerprint
    unique index still rejects the second vote.
    """

    __tablename__ = "site_likes"
    __table_args__ = (
        UniqueConstraint("voter_key", name="uq_site_likes_voter"),
        Index("ix_site_likes_fingerprint", "fingerprint"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    # Salted hash of the browser's like-cookie; never the cookie itself.
    voter_key: Mapped[str] = mapped_column(String(64), nullable=False)
    # Salted hash of IP + UA, so a new cookie from the same client is still one vote.
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(500))
    # Reserved for the day accounts arrive: a real user id outranks the cookie.
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class TestingTool(Base, TimestampMixin):
    """An AI testing tool the channel has actually looked at.

    Kept separate from `projects`: most of these are commercial SaaS with no
    GitHub stars, and a tool carries price, deployment and a verdict that a
    project row has nowhere to put. An optional `project_id` links the open
    source ones so the two views stay consistent.
    """

    __tablename__ = "testing_tools"
    __table_args__ = (
        Index("ix_testing_tools_status_category", "status", "category_key"),
        Index("ix_testing_tools_featured", "featured_rank"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    vendor: Mapped[str | None] = mapped_column(String(160))
    website_url: Mapped[str] = mapped_column(Text, nullable=False)
    repo_url: Mapped[str | None] = mapped_column(Text)
    project_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"))
    logo_url: Mapped[str | None] = mapped_column(Text)

    category_key: Mapped[str] = mapped_column(String(60), nullable=False)
    summary_zh: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    summary_en: Mapped[str | None] = mapped_column(String(300))
    description_md_zh: Mapped[str] = mapped_column(Text, nullable=False, default="")
    description_md_en: Mapped[str | None] = mapped_column(Text)

    pricing_model: Mapped[str] = mapped_column(String(30), nullable=False, default="unknown")
    price_note: Mapped[str | None] = mapped_column(String(200))
    deployment: Mapped[str] = mapped_column(String(30), nullable=False, default="unknown")
    features: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    pros: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    cons: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    best_for: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    not_for: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)

    editor_score: Mapped[float | None] = mapped_column(Numeric(4, 1))
    verdict: Mapped[str] = mapped_column(String(30), nullable=False, default="watch")
    tested_at: Mapped[date | None] = mapped_column(Date)
    last_verified_at: Mapped[date | None] = mapped_column(Date)

    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    featured_rank: Mapped[int | None] = mapped_column(Integer)
    sponsor_label: Mapped[str | None] = mapped_column(String(60))
    seo_title: Mapped[str | None] = mapped_column(String(200))
    seo_description: Mapped[str | None] = mapped_column(String(300))


class TestingReview(Base, TimestampMixin):
    """A hands-on write-up. Only published reviews are public."""

    __tablename__ = "testing_reviews"
    __table_args__ = (Index("ix_testing_reviews_status_published", "status", "published_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    tool_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("testing_tools.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    dek: Mapped[str | None] = mapped_column(String(500))
    body_md: Mapped[str] = mapped_column(Text, nullable=False, default="")
    body_md_en: Mapped[str | None] = mapped_column(Text)
    verdict: Mapped[str] = mapped_column(String(30), nullable=False, default="reference")
    tested_at: Mapped[date | None] = mapped_column(Date)
    test_env: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    author: Mapped[str] = mapped_column(String(120), nullable=False, default="TECH RADAR")
    cover_image_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    seo_title: Mapped[str | None] = mapped_column(String(200))
    seo_description: Mapped[str | None] = mapped_column(String(300))


class Subscriber(Base, TimestampMixin):
    """A double opt-in newsletter subscriber.

    The address is optional at rest because PIPL deletion blanks it; the salted
    hash stays so the same address cannot be re-added by an import.
    """

    __tablename__ = "subscribers"
    __table_args__ = (
        UniqueConstraint("email_hash", name="uq_subscribers_email_hash"),
        Index("ix_subscribers_status_created", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    email: Mapped[str | None] = mapped_column(String(320))
    email_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    frequency: Mapped[str] = mapped_column(String(20), nullable=False, default="weekly")
    interests: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    source: Mapped[str | None] = mapped_column(String(80))
    utm_source: Mapped[str | None] = mapped_column(String(120))
    utm_medium: Mapped[str | None] = mapped_column(String(120))
    utm_campaign: Mapped[str | None] = mapped_column(String(160))
    referrer: Mapped[str | None] = mapped_column(Text)
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    confirm_token_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    confirm_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    manage_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
    manage_token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    unsubscribed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    bounce_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class SubscriberEvent(Base):
    """The audit trail behind a subscriber's state: requested, confirmed, …"""

    __tablename__ = "subscriber_events"
    __table_args__ = (
        Index("ix_subscriber_events_subscriber_created", "subscriber_id", "created_at"),
        Index("ix_subscriber_events_event_created", "event", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    subscriber_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("subscribers.id", ondelete="CASCADE"))
    event: Mapped[str] = mapped_column(String(30), nullable=False)
    source: Mapped[str | None] = mapped_column(String(80))
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class EmailCampaign(Base, TimestampMixin):
    __tablename__ = "email_campaigns"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    subject: Mapped[str] = mapped_column(String(300), nullable=False)
    preheader: Mapped[str | None] = mapped_column(String(300))
    body_md: Mapped[str] = mapped_column(Text, nullable=False)
    segment: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("admin_users.id"))
    total_recipients: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sent_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class EmailDelivery(Base):
    __tablename__ = "email_deliveries"
    __table_args__ = (
        UniqueConstraint("campaign_id", "subscriber_id", name="uq_email_delivery_campaign_subscriber"),
        Index("ix_email_deliveries_campaign_status", "campaign_id", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    campaign_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("email_campaigns.id", ondelete="CASCADE"))
    subscriber_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("subscribers.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    error: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AnalyticsEvent(Base):
    """A first-party event. No third-party script is loaded to collect it.

    The column is `payload`, not `metadata`: SQLAlchemy's Declarative API owns
    `Base.metadata`, so a mapped attribute with that name breaks the class.
    """

    __tablename__ = "analytics_events"
    __table_args__ = (
        Index("ix_analytics_events_name_created", "event_name", "created_at"),
        Index("ix_analytics_events_source_created", "utm_source", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    event_name: Mapped[str] = mapped_column(String(40), nullable=False)
    path: Mapped[str] = mapped_column(String(300), nullable=False)
    visitor_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    session_id: Mapped[str | None] = mapped_column(String(64))
    referrer: Mapped[str | None] = mapped_column(Text)
    utm_source: Mapped[str | None] = mapped_column(String(120))
    utm_medium: Mapped[str | None] = mapped_column(String(120))
    utm_campaign: Mapped[str | None] = mapped_column(String(160))
    utm_content: Mapped[str | None] = mapped_column(String(160))
    utm_term: Mapped[str | None] = mapped_column(String(160))
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
