from __future__ import annotations

from datetime import date, datetime
from typing import Any, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field

T = TypeVar("T")


class Meta(BaseModel):
    request_id: str
    timestamp: datetime
    page: int | None = None
    page_size: int | None = None
    total: int | None = None


class Envelope(BaseModel, Generic[T]):
    data: T
    meta: Meta


class SourceRef(BaseModel):
    name: str
    url: str
    observed_at: datetime | None = None


class TopicOut(BaseModel):
    key: str
    name_zh: str
    description: str
    count: int


class CategoryOut(BaseModel):
    key: str
    name_zh: str
    name_en: str
    description: str | None = None
    icon: str | None = None
    count: int = 0


class MetricCard(BaseModel):
    label: str
    value: int
    delta_pct: float | None = None
    window: str
    updated_at: datetime


class ProjectCard(BaseModel):
    slug: str
    name: str
    owner: str
    full_name: str
    one_liner_zh: str | None = None
    description_zh: str | None = None
    category_key: str | None = None
    primary_language: str | None = None
    topics: list[str] = []
    site_topics: list[str] = []
    stars: int
    forks: int
    stars_delta_24h: int
    stars_delta_7d: int
    stars_delta_30d: int = 0
    created_at_source: datetime | None = None
    license_spdx: str | None = None
    repository_url: str
    homepage_url: str | None = None
    pushed_at: datetime | None = None
    last_seen_at: datetime
    archived: bool = False
    heat_score: float | None = None
    recommendation_label: str | None = None
    avatar_url: str | None = None


class ProjectDetail(ProjectCard):
    open_issues: int
    description_original: str | None = None
    first_seen_at: datetime
    snapshot_count: int = 0
    releases: list[ReleaseOut] = []
    analysis: AnalysisOut | None = None
    evidence: list[SourceRef] = []
    risks: list[str] = []


class ReleaseOut(BaseModel):
    tag_name: str
    title: str | None = None
    published_at: datetime | None = None
    html_url: str | None = None


class AnalysisOut(BaseModel):
    summary: str
    one_liner: str | None = None
    problem_solved: str | None = None
    key_features: list[str] = []
    target_users: list[str] = []
    strengths: list[str] = []
    limitations: list[str] = []
    recommendation_label: str | None = None
    evidence: list[SourceRef] = []
    uncertainties: list[str] = []
    confidence: float | None = None
    model_name: str
    model_provider: str
    prompt_version: str
    ai_generated: bool = True


class MetricPoint(BaseModel):
    observed_at: datetime
    stars: int
    forks: int


class MetricSeries(BaseModel):
    project_slug: str
    range: str
    points: list[MetricPoint]
    missing_note: str | None = None


class AgentOut(BaseModel):
    slug: str
    name: str
    agent_type: str
    category: str
    one_liner_zh: str | None = None
    description_zh: str | None = None
    repository_url: str | None = None
    official_url: str | None = None
    underlying_model: str | None = None
    stars: int
    heat_score: float | None = None
    open_source: bool = True
    tags: list[str] = []
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None
    avatar_url: str | None = None


class ModelOut(BaseModel):
    slug: str
    display_name: str
    provider: str
    model_family: str | None = None
    category: str
    open_weights: bool | None = None
    license_name: str | None = None
    context_window: int | None = None
    description_zh: str | None = None
    release_date: date | None = None
    official_url: str | None = None
    observation_score: float | None = None
    downloads: int | None = None
    likes: int | None = None
    avatar_url: str | None = None


class BenchmarkResultOut(BaseModel):
    benchmark_key: str
    benchmark_name: str
    publisher: str
    methodology_url: str | None = None
    model_version: str
    score: float
    score_unit: str
    rank: int | None = None
    evaluated_at: datetime
    source_url: str


class ModelDetail(ModelOut):
    results: list[BenchmarkResultOut] = []


class IntelligenceCard(BaseModel):
    slug: str
    title: str
    summary: str
    category: str
    tags: list[str] = []
    item_type: str
    why_it_matters: str | None = None
    ai_generated: bool
    confidence: float | None = None
    published_at: datetime | None = None
    source_published_at: datetime | None = None
    collected_at: datetime
    source_refs: list[SourceRef] = []
    entity_slug: str | None = None
    avatar_url: str | None = None


class IntelligenceDetail(IntelligenceCard):
    body_md: str | None = None


class RankingEntryOut(BaseModel):
    rank: int
    score: float
    score_breakdown: dict[str, float] = {}
    entity_type: str
    slug: str
    name: str
    subtitle: str | None = None
    metric_label: str | None = None
    metric_value: float | None = None
    delta: float | None = None
    trend: Literal["up", "down", "flat"] = "flat"
    avatar_url: str | None = None


class RankingOut(BaseModel):
    key: str
    name: str
    entity_type: str
    window_key: str
    methodology_version: str
    description: str | None = None
    weights: dict[str, float] = {}
    calculated_at: datetime | None = None
    window_start: datetime | None = None
    window_end: datetime | None = None
    coverage_note: str | None = None
    entries: list[RankingEntryOut] = []


class RankingSummary(BaseModel):
    key: str
    name: str
    entity_type: str
    window_key: str
    calculated_at: datetime | None = None


class DailySection(BaseModel):
    section_key: str
    title: str
    items: list[IntelligenceCard] = []


class DailyReportOut(BaseModel):
    report_date: date
    timezone: str
    title: str
    intro: str | None = None
    highlights: list[dict[str, Any]] = []
    stats: dict[str, Any] = {}
    status: str
    published_at: datetime | None = None
    generated_at: datetime
    sections: list[DailySection] = []


class DailyReportSummary(BaseModel):
    report_date: date
    title: str
    status: str
    published_at: datetime | None = None


class Freshness(BaseModel):
    sources_total: int
    sources_healthy: int
    last_collected_at: datetime | None = None
    published_intelligence: int
    window_note: str


class OverviewOut(BaseModel):
    report_date: date | None = None
    report_title: str | None = None
    updated_at: datetime
    freshness: Freshness
    metrics: list[MetricCard] = []
    highlights: list[ProjectCard] = []
    trending_projects: list[ProjectCard] = []
    new_projects: list[ProjectCard] = []
    agent_moves: list[AgentOut] = []
    model_moves: list[ModelOut] = []
    rankings: list[RankingOut] = []
    timeline: list[IntelligenceCard] = []
    categories: list[CategoryOut] = []


class SearchResults(BaseModel):
    projects: list[ProjectCard] = []
    intelligence: list[IntelligenceCard] = []
    agents: list[AgentOut] = []
    models: list[ModelOut] = []


# ---- admin ----


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=200)


class AdminMe(BaseModel):
    email: str
    display_name: str
    role: str
    csrf_token: str


class ReviewQueueItem(BaseModel):
    id: UUID
    slug: str
    title: str
    summary: str
    category: str
    item_type: str
    status: str
    ai_generated: bool
    confidence: float | None = None
    created_at: datetime
    source_refs: list[SourceRef] = []


class ReviewDetail(ReviewQueueItem):
    body_md: str | None = None
    why_it_matters: str | None = None
    tags: list[str] = []
    entity_type: str | None = None
    entity_slug: str | None = None
    entity_snapshot: dict[str, Any] = {}
    audit_log: list[dict[str, Any]] = []


class ReviewPatch(BaseModel):
    title: str | None = None
    summary: str | None = None
    body_md: str | None = None
    why_it_matters: str | None = None
    category: str | None = None
    tags: list[str] | None = None


class ReviewDecision(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class SourceOut(BaseModel):
    id: UUID
    key: str
    name: str
    enabled: bool
    status: str
    base_url: str | None = None
    last_success_at: datetime | None = None
    last_error_at: datetime | None = None
    last_error: str | None = None
    last_run: dict[str, Any] | None = None


class SourcePatch(BaseModel):
    enabled: bool


class TaskOut(BaseModel):
    id: UUID
    source_key: str
    source_name: str
    status: str
    trigger: str
    started_at: datetime
    finished_at: datetime | None = None
    requests: int
    read_count: int
    created_count: int
    updated_count: int
    skipped_count: int
    failed_count: int
    error_summary: str | None = None


class TaskDetail(TaskOut):
    cursor: str | None = None


class AdminOverview(BaseModel):
    pending_review: int
    published_intelligence: int
    projects: int
    agents: int
    models: int
    reports: int
    sources_degraded: int
    last_success_at: datetime | None = None


ProjectDetail.model_rebuild()


class SubmissionIn(BaseModel):
    repo_url: str = Field(min_length=10, max_length=300)
    reason: str | None = Field(default=None, max_length=2000)


class SubmissionOut(BaseModel):
    status: str
    repo_full_name: str


class AnalyticsDay(BaseModel):
    view_date: date
    visitors: int
    views: int


class AnalyticsPath(BaseModel):
    path: str
    visitors: int
    views: int


class AdminAnalytics(BaseModel):
    today_visitors: int
    today_views: int
    yesterday_visitors: int
    last7_visitors: int
    last30_visitors: int
    days: list[AnalyticsDay] = []
    top_paths: list[AnalyticsPath] = []


class PageViewIn(BaseModel):
    path: str = Field(min_length=1, max_length=300)
