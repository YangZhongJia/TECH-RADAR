from __future__ import annotations

from datetime import date, datetime
from typing import Any, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.base import InputModel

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
    name_en: str = ""
    description: str
    description_en: str = ""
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
    deep_analysis: DeepAnalysisOut | None = None
    evidence: list[SourceRef] = []
    risks: list[str] = []


class UseCaseOut(BaseModel):
    title: str
    body: str


class DeepAnalysisOut(BaseModel):
    """Long-form LLM analysis. Absent until the nightly job has run for this project."""

    positioning: str | None = None
    problem_solved: str | None = None
    how_it_works: str | None = None
    key_features: list[str] = []
    use_cases: list[UseCaseOut] = []
    target_users: list[str] = []
    strengths: list[str] = []
    limitations: list[str] = []
    adoption_notes: list[str] = []
    getting_started: str | None = None
    model_name: str = ""
    prompt_version: str = "v2"
    generated_at: datetime | None = None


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
    # Scoring weights are internal. They are deliberately not part of the
    # public contract, so no client can read them from the API.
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
    # Sum of stars across every published project, and the real collection
    # cadence so the hero can state how often GitHub is polled.
    total_stars: int = 0
    # Minutes between the fastest scheduled collection; the client words it.
    sync_interval_minutes: int = 0
    # How much is being watched, so the hero can state the real scale.
    sources_watched: int = 0
    runs_today: int = 0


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


class LoginIn(InputModel):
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


class SubmissionIn(InputModel):
    repo_url: str = Field(min_length=10, max_length=300)
    reason: str | None = Field(default=None, max_length=2000)


class SubmissionOut(BaseModel):
    status: str
    repo_full_name: str


FEEDBACK_CATEGORIES = ("correction", "suggestion", "bug", "other")


class FeedbackIn(InputModel):
    category: str = Field(default="other", max_length=30)
    message: str = Field(min_length=4, max_length=4000)
    page_path: str | None = Field(default=None, max_length=300)
    contact: str | None = Field(default=None, max_length=200)


class LikesOut(BaseModel):
    """The site's vote total, and whether this visitor already counted."""

    total: int
    liked: bool
    observed_at: datetime


class FeedbackOut(BaseModel):
    status: str


class FeedbackRow(BaseModel):
    """One message as the operator sees it."""

    id: str
    category: str
    message: str
    page_path: str | None
    contact: str | None
    status: str
    created_at: datetime


class AnalyticsDay(BaseModel):
    view_date: date
    visitors: int
    views: int


class AnalyticsPath(BaseModel):
    path: str
    visitors: int
    views: int


class VisitorRow(BaseModel):
    """One visitor on one day, with the evidence behind the verdict."""

    ip: str | None = None
    user_agent: str | None = None
    is_bot: bool
    bot_reason: str | None = None
    views: int
    paths: int
    first_seen_at: datetime
    last_seen_at: datetime


class DashboardTrafficPoint(BaseModel):
    view_date: date
    visitors: int
    views: int
    human: int
    bot: int


class DashboardHourPoint(BaseModel):
    hour: int
    views: int
    visitors: int


class DashboardPath(BaseModel):
    path: str
    visitors: int
    views: int


class DashboardTraffic(BaseModel):
    today_visitors: int
    today_views: int
    today_human: int
    today_bot: int
    yesterday_visitors: int
    yesterday_views: int
    last7_visitors: int
    last7_views: int
    last30_visitors: int
    last30_views: int
    prev_visitors: int
    prev_views: int
    days: list[DashboardTrafficPoint]
    hours: list[DashboardHourPoint]
    top_paths: list[DashboardPath]


class DashboardEngagement(BaseModel):
    likes_total: int
    likes_today: int
    likes_7d: int
    submissions_total: int
    submissions_7d: int
    submissions_pending: int
    feedback_total: int
    feedback_7d: int
    feedback_pending: int


class DashboardContent(BaseModel):
    projects: int
    agents: int
    models: int
    reports: int
    published_items: int
    pending_review: int
    published_today: int
    report_today_items: int | None
    report_today_status: str | None


class DashboardSource(BaseModel):
    key: str
    name: str
    status: str
    enabled: bool
    last_success_at: datetime | None
    last_error_at: datetime | None
    items_in_range: int
    runs_in_range: int
    failed_runs_in_range: int


class DashboardCollection(BaseModel):
    runs_24h: int
    failed_24h: int
    created_24h: int
    last_run_at: datetime | None


class AdminDashboard(BaseModel):
    generated_at: datetime
    range_days: int
    traffic: DashboardTraffic
    engagement: DashboardEngagement
    content: DashboardContent
    sources: list[DashboardSource]
    collection: DashboardCollection


class AdminAnalytics(BaseModel):
    today_visitors: int
    today_views: int
    yesterday_visitors: int
    last7_visitors: int
    last30_visitors: int
    # Split so "38 visitors" cannot hide how many were crawlers.
    today_human: int = 0
    today_bot: int = 0
    days: list[AnalyticsDay] = []
    top_paths: list[AnalyticsPath] = []
    visitors: list[VisitorRow] = []


class PageViewIn(InputModel):
    path: str = Field(min_length=1, max_length=300)


class ModelPriceOut(BaseModel):
    model_key: str
    display_name: str
    provider: str
    input_cost_per_million: float
    output_cost_per_million: float
    blended_cost_per_million: float
    context_window: int | None = None
    max_output_tokens: int | None = None
    supports_function_calling: bool | None = None
    supports_vision: bool | None = None
    source: str | None = None


class ModelPriceBoard(BaseModel):
    """Cheapest token plans, plus the providers and families behind them."""

    entries: list[ModelPriceOut] = []
    providers: list[str] = []
    families: list[str] = []
    total: int = 0
    observed_at: datetime | None = None
    blend_note: str = ""


class CodingPlanOut(BaseModel):
    vendor_id: str
    vendor_name: str
    plan_name: str
    region: str = "global"
    category: str | None = None
    price_usd: float
    price_original: str | None = None
    billing: str | None = None
    included: str | None = None
    limits: str | None = None
    overage: str | None = None
    reset: str | None = None
    notes: str | None = None
    free_tier: bool = False
    source_url: str | None = None
    vendor_domain: str | None = None
    verified_at: date | None = None


class CodingPlanBoard(BaseModel):
    """Subscription plans, cheapest first. Not per-token rates."""

    entries: list[CodingPlanOut] = []
    categories: list[str] = []
    regions: list[str] = ["global", "cn"]
    total: int = 0
    observed_at: datetime | None = None
    verified_at: date | None = None
