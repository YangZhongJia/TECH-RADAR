export interface Meta {
  request_id: string
  timestamp: string
  page: number | null
  page_size: number | null
  total: number | null
}

export interface Envelope<T> {
  data: T
  meta: Meta
}

export interface SourceRef {
  name: string
  url: string
  observed_at: string | null
}

export interface Topic {
  key: string
  name_zh: string
  name_en?: string
  description: string
  count: number
}

export interface TopicDetail extends Topic {
  top_projects: ProjectCardData[]
}

export interface Category {
  key: string
  name_zh: string
  name_en: string
  description: string | null
  icon: string | null
  count: number
}

export interface MetricCardData {
  label: string
  value: number
  delta_pct: number | null
  window: string
  updated_at: string
}

export interface ProjectCardData {
  slug: string
  name: string
  owner: string
  full_name: string
  one_liner_zh: string | null
  description_zh: string | null
  category_key: string | null
  primary_language: string | null
  topics: string[]
  site_topics: string[]
  stars: number
  forks: number
  stars_delta_24h: number
  stars_delta_7d: number
  stars_delta_30d: number
  created_at_source: string | null
  license_spdx: string | null
  repository_url: string
  homepage_url: string | null
  pushed_at: string | null
  last_seen_at: string
  archived: boolean
  heat_score: number | null
  recommendation_label: string | null
  avatar_url: string | null
}

export interface Release {
  tag_name: string
  title: string | null
  published_at: string | null
  html_url: string | null
}

export interface Analysis {
  summary: string
  one_liner: string | null
  problem_solved: string | null
  key_features: string[]
  target_users: string[]
  strengths: string[]
  limitations: string[]
  recommendation_label: string | null
  evidence: SourceRef[]
  uncertainties: string[]
  confidence: number | null
  model_name: string
  model_provider: string
  prompt_version: string
  ai_generated: boolean
}

export interface UseCase {
  title: string
  body: string
}

export interface DeepAnalysis {
  positioning: string | null
  problem_solved: string | null
  how_it_works: string | null
  key_features: string[]
  use_cases: UseCase[]
  target_users: string[]
  strengths: string[]
  limitations: string[]
  adoption_notes: string[]
  getting_started: string | null
  model_name: string
  prompt_version: string
  generated_at: string | null
}

export interface ProjectDetailData extends ProjectCardData {
  open_issues: number
  description_original: string | null
  first_seen_at: string
  snapshot_count: number
  releases: Release[]
  analysis: Analysis | null
  deep_analysis: DeepAnalysis | null
  evidence: SourceRef[]
  risks: string[]
}

export interface MetricPoint {
  observed_at: string
  stars: number
  forks: number
}

export interface MetricSeries {
  project_slug: string
  range: string
  points: MetricPoint[]
  missing_note: string | null
}

export interface AgentData {
  slug: string
  name: string
  agent_type: string
  category: string
  one_liner_zh: string | null
  description_zh: string | null
  repository_url: string | null
  official_url: string | null
  underlying_model: string | null
  stars: number
  heat_score: number | null
  open_source: boolean
  tags: string[]
  first_seen_at: string | null
  last_seen_at: string | null
  avatar_url: string | null
}

export interface ModelData {
  slug: string
  display_name: string
  provider: string
  model_family: string | null
  category: string
  open_weights: boolean | null
  license_name: string | null
  context_window: number | null
  description_zh: string | null
  release_date: string | null
  official_url: string | null
  observation_score: number | null
  downloads: number | null
  likes: number | null
  avatar_url: string | null
}

export interface BenchmarkResult {
  benchmark_key: string
  benchmark_name: string
  publisher: string
  methodology_url: string | null
  model_version: string
  score: number
  score_unit: string
  rank: number | null
  evaluated_at: string
  source_url: string
}

export interface ModelDetailData extends ModelData {
  results: BenchmarkResult[]
}

export interface IntelligenceCardData {
  slug: string
  title: string
  summary: string
  category: string
  tags: string[]
  item_type: string
  why_it_matters: string | null
  ai_generated: boolean
  confidence: number | null
  published_at: string | null
  source_published_at: string | null
  collected_at: string
  source_refs: SourceRef[]
  entity_slug: string | null
  avatar_url: string | null
}

export interface IntelligenceDetailData extends IntelligenceCardData {
  body_md: string | null
}

export interface RankingEntry {
  rank: number
  score: number
  score_breakdown: Record<string, number>
  entity_type: string
  slug: string
  name: string
  subtitle: string | null
  metric_label: string | null
  metric_value: number | null
  delta: number | null
  trend: 'up' | 'down' | 'flat'
  avatar_url: string | null
}

export interface RankingData {
  key: string
  name: string
  entity_type: string
  window_key: string
  methodology_version: string
  description: string | null
  weights: Record<string, number>
  calculated_at: string | null
  window_start: string | null
  window_end: string | null
  coverage_note: string | null
  entries: RankingEntry[]
}

export interface DailySection {
  section_key: string
  title: string
  items: IntelligenceCardData[]
}

export interface DailyReportData {
  report_date: string
  timezone: string
  title: string
  intro: string | null
  highlights: { slug: string; title: string; summary: string; category: string }[]
  stats: Record<string, string | number | boolean>
  status: string
  published_at: string | null
  generated_at: string
  sections: DailySection[]
}

export interface DailySummary {
  report_date: string
  title: string
  status: string
  published_at: string | null
}

export interface Freshness {
  sources_total: number
  sources_healthy: number
  last_collected_at: string | null
  published_intelligence: number
  window_note: string
  total_stars: number
  sync_interval_minutes: number
  sources_watched: number
  runs_today: number
}

export interface OverviewData {
  report_date: string | null
  report_title: string | null
  updated_at: string
  freshness: Freshness
  metrics: MetricCardData[]
  highlights: ProjectCardData[]
  trending_projects: ProjectCardData[]
  new_projects: ProjectCardData[]
  agent_moves: AgentData[]
  model_moves: ModelData[]
  rankings: RankingData[]
  timeline: IntelligenceCardData[]
  categories: Category[]
}

export interface SearchResults {
  projects: ProjectCardData[]
  intelligence: IntelligenceCardData[]
  agents: AgentData[]
  models: ModelData[]
}

export interface AdminMe {
  email: string
  display_name: string
  role: string
  csrf_token: string
}

export interface ReviewQueueItem {
  id: string
  slug: string
  title: string
  summary: string
  category: string
  item_type: string
  status: string
  ai_generated: boolean
  confidence: number | null
  created_at: string
  source_refs: SourceRef[]
}

export interface ReviewDetailData extends ReviewQueueItem {
  body_md: string | null
  why_it_matters: string | null
  tags: string[]
  entity_type: string | null
  entity_slug: string | null
  entity_snapshot: Record<string, unknown>
  audit_log: { action: string; reason: string | null; created_at: string }[]
}

export interface SourceData {
  id: string
  key: string
  name: string
  enabled: boolean
  status: string
  base_url: string | null
  last_success_at: string | null
  last_error_at: string | null
  last_error: string | null
  last_run: { status: string; started_at: string; read_count: number; created_count: number; updated_count: number } | null
}

export interface TaskData {
  id: string
  source_key: string
  source_name: string
  status: string
  trigger: string
  started_at: string
  finished_at: string | null
  requests: number
  read_count: number
  created_count: number
  updated_count: number
  skipped_count: number
  failed_count: number
  error_summary: string | null
}

export interface AdminOverviewData {
  pending_review: number
  published_intelligence: number
  projects: number
  agents: number
  models: number
  reports: number
  sources_degraded: number
  last_success_at: string | null
}

export interface AnalyticsDay {
  view_date: string
  visitors: number
  views: number
}

export interface AnalyticsPath {
  path: string
  visitors: number
  views: number
}

export interface VisitorRowData {
  ip: string | null
  user_agent: string | null
  is_bot: boolean
  bot_reason: string | null
  views: number
  paths: number
  first_seen_at: string
  last_seen_at: string
}

export interface FeedbackRowData {
  id: string
  category: string
  message: string
  page_path: string | null
  contact: string | null
  status: string
  created_at: string
}

export interface AdminAnalyticsData {
  today_visitors: number
  today_views: number
  yesterday_visitors: number
  last7_visitors: number
  last30_visitors: number
  today_human: number
  today_bot: number
  days: AnalyticsDay[]
  top_paths: AnalyticsPath[]
  visitors: VisitorRowData[]
}

export interface ModelPriceEntry {
  model_key: string
  display_name: string
  provider: string
  input_cost_per_million: number
  output_cost_per_million: number
  blended_cost_per_million: number
  context_window: number | null
  max_output_tokens: number | null
  supports_function_calling: boolean | null
  supports_vision: boolean | null
  source: string | null
}

export interface CodingPlan {
  vendor_id: string
  vendor_name: string
  plan_name: string
  region: string
  category: string | null
  price_usd: number
  price_original: string | null
  billing: string | null
  included: string | null
  limits: string | null
  overage: string | null
  reset: string | null
  notes: string | null
  free_tier: boolean
  source_url: string | null
  vendor_domain: string | null
  verified_at: string | null
}

export interface CodingPlanBoard {
  entries: CodingPlan[]
  categories: string[]
  regions: string[]
  total: number
  observed_at: string | null
  verified_at: string | null
}

export interface ModelPriceBoard {
  entries: ModelPriceEntry[]
  providers: string[]
  families: string[]
  total: number
  observed_at: string | null
  blend_note: string
}

export interface LikesData {
  total: number
  liked: boolean
  observed_at: string
}

export interface DashboardTrafficPoint {
  view_date: string
  visitors: number
  views: number
  human: number
  bot: number
}

export interface DashboardHourPoint {
  hour: number
  views: number
  visitors: number
}

export interface DashboardPath {
  path: string
  visitors: number
  views: number
}

export interface AdminDashboardTraffic {
  today_visitors: number
  today_views: number
  today_human: number
  today_bot: number
  yesterday_visitors: number
  yesterday_views: number
  last7_visitors: number
  last7_views: number
  last30_visitors: number
  last30_views: number
  prev_visitors: number
  prev_views: number
  days: DashboardTrafficPoint[]
  hours: DashboardHourPoint[]
  top_paths: DashboardPath[]
}

export interface AdminDashboardEngagement {
  likes_total: number
  likes_today: number
  likes_7d: number
  submissions_total: number
  submissions_7d: number
  submissions_pending: number
  feedback_total: number
  feedback_7d: number
  feedback_pending: number
}

export interface AdminDashboardContent {
  projects: number
  agents: number
  models: number
  reports: number
  published_items: number
  pending_review: number
  published_today: number
  report_today_items: number | null
  report_today_status: string | null
}

export interface AdminDashboardSource {
  key: string
  name: string
  status: string
  enabled: boolean
  last_success_at: string | null
  last_error_at: string | null
  items_in_range: number
  runs_in_range: number
  failed_runs_in_range: number
}

export interface AdminDashboardData {
  generated_at: string
  range_days: number
  traffic: AdminDashboardTraffic
  engagement: AdminDashboardEngagement
  content: AdminDashboardContent
  sources: AdminDashboardSource[]
  collection: {
    runs_24h: number
    failed_24h: number
    created_24h: number
    last_run_at: string | null
  }
}
