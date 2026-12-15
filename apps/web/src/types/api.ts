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

/* ---------- testing channel (/testing) ---------- */

export type TestingPricingModel = 'open_source' | 'free' | 'freemium' | 'paid' | 'enterprise' | 'unknown'
export type TestingDeployment = 'saas' | 'self_hosted' | 'hybrid' | 'unknown'
export type TestingVerdict = 'worth_trying' | 'watch' | 'avoid' | 'reference'

export interface ToolCardData {
  slug: string
  name: string
  vendor: string | null
  category_key: string
  category_name: string
  summary_zh: string
  pricing_model: TestingPricingModel
  price_note: string | null
  deployment: TestingDeployment
  verdict: TestingVerdict
  editor_score: number | null
  logo_url: string | null
  featured_rank: number | null
  last_verified_at: string | null
}

export interface ReviewCardData {
  slug: string
  title: string
  dek: string | null
  verdict: TestingVerdict
  tested_at: string | null
  author: string
  tool_name: string | null
  cover_image_url: string | null
  published_at: string | null
}

export interface TestingCategoryCount {
  key: string
  name: string
  description: string | null
  count: number
}

export interface TestingOverviewData {
  total_tools: number
  total_reviews: number
  last_verified_at: string | null
  featured: ToolCardData[]
  categories: TestingCategoryCount[]
  latest_reviews: ReviewCardData[]
  daily_items: IntelligenceCardData[]
  subscribe: { weekly_issue: string; subscriber_count: number }
}

export interface ToolFeature {
  title: string
  body: string
}

export interface ToolSeo {
  title: string
  description: string
}

export interface ToolDetailData extends ToolCardData {
  description_md_zh: string
  summary_en: string | null
  features: ToolFeature[]
  pros: string[]
  cons: string[]
  best_for: string[]
  not_for: string[]
  tested_at: string | null
  website_url: string
  repo_url: string | null
  sponsor_label: string | null
  project: ProjectCardData | null
  reviews: ReviewCardData[]
  seo: ToolSeo
}

/** The tool box carried by a review: the card fields plus its two audience lists. */
export interface ReviewToolData extends ToolCardData {
  best_for?: string[]
  not_for?: string[]
}

export interface TestingReviewDetailData extends ReviewCardData {
  body_md: string
  test_env: Record<string, string>
  tool: ReviewToolData | null
  related: ReviewCardData[]
  seo: ToolSeo
}

export interface TestingToolsQuery {
  q?: string
  category?: string
  pricing?: string
  deployment?: string
  verdict?: string
  sort?: string
  page?: number
  page_size?: number
}

/* ---------- admin: testing channel, subscribers, campaigns, funnel, SEO ---------- */

export type TestingToolStatus = 'draft' | 'published' | 'archived'
export type TestingReviewStatus = 'draft' | 'published' | 'archived'
export type SubscriberStatus = 'pending' | 'confirmed' | 'unsubscribed' | 'bounced' | 'deleted'
export type CampaignStatus = 'draft' | 'queued' | 'sending' | 'sent' | 'failed'

export interface ToolAdminData {
  id: string
  slug: string
  name: string
  vendor: string | null
  website_url: string
  repo_url: string | null
  project_id: string | null
  logo_url: string | null
  category_key: string
  category_name: string
  summary_zh: string
  summary_en: string | null
  description_md_zh: string
  description_md_en: string | null
  pricing_model: TestingPricingModel
  price_note: string | null
  deployment: TestingDeployment
  features: ToolFeature[]
  pros: string[]
  cons: string[]
  best_for: string[]
  not_for: string[]
  editor_score: number | null
  verdict: TestingVerdict
  tested_at: string | null
  last_verified_at: string | null
  status: TestingToolStatus
  featured_rank: number | null
  sponsor_label: string | null
  seo_title: string | null
  seo_description: string | null
  created_at: string
  updated_at: string
}

export interface ReviewAdminData {
  id: string
  slug: string
  tool_id: string | null
  tool_name: string | null
  title: string
  dek: string | null
  body_md: string
  body_md_en: string | null
  verdict: TestingVerdict
  tested_at: string | null
  test_env: Record<string, unknown>
  author: string
  cover_image_url: string | null
  status: TestingReviewStatus
  published_at: string | null
  seo_title: string | null
  seo_description: string | null
  created_at: string
  updated_at: string
}

export interface SubscriberRowData {
  id: string
  email_masked: string
  status: SubscriberStatus
  frequency: string
  interests: string[]
  source: string | null
  utm_source: string | null
  utm_medium: string | null
  utm_campaign: string | null
  created_at: string
  confirmed_at: string | null
  last_sent_at: string | null
}

export interface SubscriberStatsData {
  total: number
  confirmed: number
  pending: number
  unsubscribed: number
  bounced: number
  deleted: number
  new_7d: number
  confirm_rate: number
}

export interface CampaignSegmentData {
  status: string[]
  interests: string[]
  source: string | null
}

export interface CampaignData {
  id: string
  subject: string
  preheader: string | null
  body_md: string
  segment: CampaignSegmentData
  status: CampaignStatus
  scheduled_at: string | null
  sent_at: string | null
  created_by: string | null
  total_recipients: number
  sent_count: number
  failed_count: number
  created_at: string
  updated_at: string
}

export interface CampaignDeliveryData {
  id: number
  subscriber_id: string
  status: string
  error: string | null
  sent_at: string | null
}

export interface CampaignDetailData extends CampaignData {
  recent_failures: CampaignDeliveryData[]
}

export interface FunnelRatesData {
  visit_to_submit: number
  submit_to_confirm: number
  confirm_to_unsub: number
}

export interface FunnelSourceData {
  source: string
  visits: number
  submits: number
  confirms: number
  confirm_rate: number
}

export interface FunnelData {
  range_days: number
  visits: number
  subscribe_views: number
  submits: number
  confirms: number
  unsubscribes: number
  rates: FunnelRatesData
  sources: FunnelSourceData[]
}

export interface SeoHealthData {
  tools_published: number
  reviews_published: number
  tools_missing_seo_title: number
  tools_missing_seo_description: number
  tools_missing_description: number
  tools_never_verified: number
  reviews_missing_seo_title: number
  reviews_missing_seo_description: number
  reviews_missing_body: number
  sitemap_urls: Record<string, number>
}

export type AdminToolsQuery = {
  status?: string
  q?: string
  category?: string
  pricing?: string[]
  deployment?: string[]
  verdict?: string[]
  page?: number
  page_size?: number
}

export type AdminReviewsQuery = {
  status?: string
  verdict?: string
  q?: string
  page?: number
  page_size?: number
}

export type AdminSubscribersQuery = {
  status?: string
  source?: string
  frequency?: string
  q?: string
  days?: number
  page?: number
  page_size?: number
}

export type AdminCampaignsQuery = {
  status?: string
  page?: number
  page_size?: number
}

export interface SubscribePayload {
  email: string
  frequency: string
  interests: string[]
  consent: boolean
  source?: string
  utm?: Record<string, string>
  referrer?: string | null
}

export interface SubscriptionStatusData {
  status: string
  email_masked: string
  frequency: string
}

export interface SubscriptionPreferencesData {
  status: string
  frequency: string
  interests: string[]
}

export interface SubscriptionConfirmData {
  status: string
  frequency: string
}
