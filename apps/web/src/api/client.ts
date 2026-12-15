import type {
  AdminAnalyticsData,
  AdminCampaignsQuery,
  AdminReviewsQuery,
  AdminSubscribersQuery,
  AdminToolsQuery,
  CampaignData,
  CampaignDetailData,
  FeedbackRowData,
  AdminDashboardData,
  AdminMe,
  AdminOverviewData,
  AgentData,
  Category,
  DailyReportData,
  DailySummary,
  Envelope,
  IntelligenceCardData,
  IntelligenceDetailData,
  LikesData,
  MetricSeries,
  ModelData,
  ModelDetailData,
  CodingPlanBoard,
  ModelPriceBoard,
  OverviewData,
  ProjectCardData,
  ProjectDetailData,
  RankingData,
  Topic,
  TopicDetail,
  ReviewAdminData,
  ReviewDetailData,
  ReviewQueueItem,
  SearchResults,
  SeoHealthData,
  SourceData,
  SubscriberRowData,
  SubscriberStatsData,
  FunnelData,
  SubscribePayload,
  SubscriptionConfirmData,
  SubscriptionPreferencesData,
  SubscriptionStatusData,
  TaskData,
  TestingCategoryCount,
  TestingOverviewData,
  TestingToolsQuery,
  ToolAdminData,
  ToolCardData,
  ToolDetailData,
  ReviewCardData,
  TestingReviewDetailData,
} from '@/types/api'

import { localeSignal, t } from '@/utils/i18n'
const BASE = '/api/v1'

/**
 * Server messages are Chinese constants. Map the known error codes to localized
 * copy; unknown codes fall back to the server message so nothing is swallowed.
 */
function localizedError(code: string | undefined, message: string | undefined, path: string): string {
  if (!code) return message ?? ''
  if (code === 'NOT_FOUND') {
    const scope = /^\/projects/.test(path)
      ? 'project'
      : /^\/rankings/.test(path)
        ? 'ranking'
        : /^\/testing/.test(path)
          ? 'testing'
          : /^\/agents/.test(path)
          ? 'agent'
          : /^\/models/.test(path)
            ? 'model'
            : /^\/intelligence/.test(path)
              ? 'intelligence'
              : 'default'
    const key = `api.NOT_FOUND.${scope}`
    const text = t(key)
    return text === key ? (message ?? '') : text
  }
  const key = `api.${code}`
  const text = t(key)
  return text === key ? (message ?? '') : text
}

export class ApiError extends Error {
  code: string
  status: number
  requestId: string | null

  constructor(message: string, code: string, status: number, requestId: string | null) {
    super(message)
    this.code = code
    this.status = status
    this.requestId = requestId
  }
}

let csrfToken: string | null = null

export function setCsrfToken(token: string | null) {
  csrfToken = token
}

async function request<T>(path: string, init: RequestInit = {}): Promise<Envelope<T>> {
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')
  // The API keeps one column per language; ask for the one the UI is showing.
  headers.set('Accept-Language', localeSignal.value)
  if (init.body) headers.set('Content-Type', 'application/json')
  if (csrfToken && init.method && init.method !== 'GET') headers.set('X-CSRF-Token', csrfToken)
  let response: Response
  try {
    response = await fetch(`${BASE}${path}`, { ...init, headers, credentials: 'include' })
  } catch {
    throw new ApiError(t('err.network'), 'NETWORK_ERROR', 0, null)
  }
  let payload: unknown = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }
  if (!response.ok) {
    const err = (payload as { error?: { code?: string; message?: string; request_id?: string } } | null)?.error
    throw new ApiError(
      localizedError(err?.code, err?.message, path) || t('err.http').replace('{status}', String(response.status)),
      err?.code || 'HTTP_ERROR',
      response.status,
      err?.request_id ?? null,
    )
  }
  return payload as Envelope<T>
}

type QueryValue = string | number | boolean | null | undefined | string[]

function qs(params: Record<string, QueryValue>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === null || value === undefined || value === '') continue
    // List filters (pricing, deployment, verdict) repeat the key per value.
    if (Array.isArray(value)) {
      for (const entry of value) {
        if (entry) search.append(key, entry)
      }
      continue
    }
    search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

/** Fetch a non-JSON response (the subscriber CSV) with the session cookie. */
async function requestBlob(path: string): Promise<Blob> {
  let response: Response
  try {
    response = await fetch(`${BASE}${path}`, {
      credentials: 'include',
      headers: { Accept: 'text/csv' },
    })
  } catch {
    throw new ApiError(t('err.network'), 'NETWORK_ERROR', 0, null)
  }
  if (!response.ok) {
    let payload: unknown = null
    try {
      payload = await response.json()
    } catch {
      payload = null
    }
    const err = (payload as { error?: { code?: string; message?: string; request_id?: string } } | null)?.error
    throw new ApiError(
      localizedError(err?.code, err?.message, path) || t('err.http').replace('{status}', String(response.status)),
      err?.code || 'HTTP_ERROR',
      response.status,
      err?.request_id ?? null,
    )
  }
  return response.blob()
}

export interface ProjectQuery {
  q?: string
  category?: string
  language?: string
  topic?: string
  sort?: string
  new_only?: boolean
  page?: number
  page_size?: number
}

export const api = {
  overview: () => request<OverviewData>('/home/overview'),
  // No body: the server owns the total and derives identity from the request.
  likes: () => request<LikesData>('/likes'),
  like: () => request<LikesData>('/likes', { method: 'POST' }),
  categories: () => request<Category[]>('/categories'),
  projects: (params: ProjectQuery = {}) =>
    request<ProjectCardData[]>(`/projects${qs(params as Record<string, string | number | boolean | undefined>)}`),
  project: (slug: string) => request<ProjectDetailData>(`/projects/${encodeURIComponent(slug)}`),
  projectMetrics: (slug: string, range: string) =>
    request<MetricSeries>(`/projects/${encodeURIComponent(slug)}/metrics${qs({ range })}`),
  rankings: () => request<RankingData[]>('/rankings'),
  ranking: (key: string) => request<RankingData>(`/rankings${qs({ type: key })}`),
  agents: (params: { q?: string; category?: string; sort?: string; page?: number; page_size?: number } = {}) =>
    request<AgentData[]>(`/agents${qs(params)}`),
  agent: (slug: string) => request<AgentData>(`/agents/${encodeURIComponent(slug)}`),
  modelPrices: (params: { q?: string; provider?: string; limit?: number } = {}) =>
    request<ModelPriceBoard>(`/model-prices${qs(params)}`),
  codingPlans: (params: { q?: string; region?: string; category?: string; limit?: number } = {}) =>
    request<CodingPlanBoard>(`/coding-plans${qs(params)}`),
  models: (params: { q?: string; provider?: string; sort?: string; page?: number; page_size?: number } = {}) =>
    request<ModelData[]>(`/models${qs(params)}`),
  model: (slug: string) => request<ModelDetailData>(`/models/${encodeURIComponent(slug)}`),
  intelligence: (params: {
    category?: string
    item_type?: string
    date?: string
    q?: string
    page?: number
    page_size?: number
  } = {}) => request<IntelligenceCardData[]>(`/intelligence${qs(params)}`),
  intelligenceItem: (slug: string) => request<IntelligenceDetailData>(`/intelligence/${encodeURIComponent(slug)}`),
  dailyList: () => request<DailySummary[]>('/daily'),
  daily: (date: string) => request<DailyReportData>(`/daily/${date}`),
  dailyLatest: () => request<DailyReportData>('/daily-latest'),
  search: (q: string) => request<SearchResults>(`/search${qs({ q, limit: 6 })}`),
  topics: () => request<Topic[]>('/topics'),
  languages: () => request<{ key: string; name: string; count: number }[]>('/languages'),
  topicDetail: (key: string, limit = 6) =>
    request<TopicDetail>(`/topics/${encodeURIComponent(key)}${qs({ limit })}`),
  compare: (repos: string) => request<ProjectCardData[]>(`/compare${qs({ repos })}`),
  benchmarkLeaderboard: (key: string) =>
    request<{
      key: string
      name: string
      publisher: string
      domain: string
      methodology_url: string | null
      description: string | null
      score_unit: string
      calculated_at: string | null
      groups: {
        model_version: string
        entries: {
          rank: number | null
          slug: string
          name: string
          provider: string
          score: number
          score_unit: string
          model_version: string
          evaluated_at: string
          source_url: string
          cost_usd: number | null
          reasoning_effort: string | null
        }[]
      }[]
      note: string
    }>(`/benchmarks/${encodeURIComponent(key)}/leaderboard`),

  /* ---------- testing channel ---------- */
  testingOverview: () => request<TestingOverviewData>('/testing/overview'),
  testingCategories: () => request<TestingCategoryCount[]>('/testing/categories'),
  testingTools: (params: TestingToolsQuery = {}) =>
    request<ToolCardData[]>(`/testing/tools${qs(params as Record<string, string | number | undefined>)}`),
  testingTool: (slug: string) => request<ToolDetailData>(`/testing/tools/${encodeURIComponent(slug)}`),
  testingReviews: (params: { page?: number; page_size?: number } = {}) =>
    request<ReviewCardData[]>(`/testing/reviews${qs(params)}`),
  testingReview: (slug: string) => request<TestingReviewDetailData>(`/testing/reviews/${encodeURIComponent(slug)}`),

  /* ---------- subscriptions (double opt-in) ---------- */
  subscribe: (payload: SubscribePayload) =>
    request<{ status: string }>('/subscriptions', { method: 'POST', body: JSON.stringify(payload) }),
  subscriptionStatus: (token: string) =>
    request<SubscriptionStatusData>('/subscriptions/status', {
      headers: { 'X-Subscription-Token': token },
    }),
  subscriptionPreferences: (token: string) =>
    request<SubscriptionPreferencesData>('/subscriptions/preferences', {
      headers: { 'X-Subscription-Token': token },
    }),
  confirmSubscription: (token: string) =>
    request<SubscriptionConfirmData>('/subscriptions/confirm', {
      method: 'POST',
      body: JSON.stringify({ token }),
    }),
  unsubscribe: (token: string) =>
    request<{ status: string }>('/subscriptions/unsubscribe', {
      method: 'POST',
      body: JSON.stringify({ token }),
    }),
  updatePreferences: (token: string, frequency: string, interests: string[]) =>
    request<SubscriptionPreferencesData>('/subscriptions/preferences', {
      method: 'PATCH',
      body: JSON.stringify({ token, frequency, interests }),
    }),
  resendConfirmation: (token: string) =>
    request<{ status: string }>('/subscriptions/resend', {
      method: 'POST',
      body: JSON.stringify({ token }),
    }),
}

export const adminApi = {
  login: (username: string, password: string) =>
    request<AdminMe>('/admin/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) }),
  logout: () => request<{ ok: boolean }>('/admin/auth/logout', { method: 'POST' }),
  me: () => request<AdminMe>('/admin/me'),
  overview: () => request<AdminOverviewData>('/admin/overview'),
  analytics: (days = 30) => request<AdminAnalyticsData>(`/admin/analytics${qs({ days })}`),
  dashboard: (days = 30) => request<AdminDashboardData>(`/admin/dashboard${qs({ days })}`),
  feedback: (status = 'pending') => request<FeedbackRowData[]>(`/admin/feedback${qs({ status })}`),
  queue: (params: { status?: string; category?: string; page?: number; page_size?: number } = {}) =>
    request<ReviewQueueItem[]>(`/admin/review/queue${qs(params)}`),
  review: (id: string) => request<ReviewDetailData>(`/admin/review/${id}`),
  patchReview: (id: string, body: Record<string, unknown>) =>
    request<ReviewDetailData>(`/admin/review/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  approve: (id: string, reason?: string) =>
    request<ReviewDetailData>(`/admin/review/${id}/approve`, {
      method: 'POST',
      body: JSON.stringify({ reason: reason ?? null }),
    }),
  reject: (id: string, reason: string) =>
    request<ReviewDetailData>(`/admin/review/${id}/reject`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
  archive: (id: string, reason?: string) =>
    request<ReviewDetailData>(`/admin/review/${id}/archive`, {
      method: 'POST',
      body: JSON.stringify({ reason: reason ?? null }),
    }),
  sources: () => request<SourceData[]>('/admin/sources'),
  toggleSource: (id: string, enabled: boolean) =>
    request<{ id: string; enabled: boolean }>(`/admin/sources/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ enabled }),
    }),
  runSource: (key: string) =>
    request<Record<string, unknown>>(`/admin/collectors/${encodeURIComponent(key)}/run`, { method: 'POST' }),
  tasks: (params: { page?: number; page_size?: number } = {}) => request<TaskData[]>(`/admin/tasks${qs(params)}`),
  buildReport: () => request<Record<string, unknown>>('/admin/reports/build', { method: 'POST' }),
  reports: () =>
    request<{ id: string; report_date: string; title: string; status: string; published_at: string | null; items: number }[]>(
      '/admin/reports',
    ),
  publishReport: (id: string) =>
    request<{ id: string; status: string }>(`/admin/reports/${id}/publish`, { method: 'POST' }),
  audit: () => request<{ id: string; action: string; target_type: string; target_id: string; reason: string | null; actor: string; created_at: string }[]>('/admin/audit'),

  /* ---------- /testing content ---------- */
  testingToolList: (params: AdminToolsQuery = {}) =>
    request<ToolAdminData[]>(`/admin/testing/tools${qs(params)}`),
  testingTool: (id: string) => request<ToolAdminData>(`/admin/testing/tools/${id}`),
  createTestingTool: (body: Record<string, unknown>) =>
    request<ToolAdminData>('/admin/testing/tools', { method: 'POST', body: JSON.stringify(body) }),
  patchTestingTool: (id: string, body: Record<string, unknown>) =>
    request<ToolAdminData>(`/admin/testing/tools/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  publishTestingTool: (id: string) =>
    request<ToolAdminData>(`/admin/testing/tools/${id}/publish`, { method: 'POST' }),
  archiveTestingTool: (id: string) =>
    request<ToolAdminData>(`/admin/testing/tools/${id}/archive`, { method: 'POST' }),
  verifyTestingTool: (id: string, verifiedAt?: string | null) =>
    request<ToolAdminData>(`/admin/testing/tools/${id}/verify`, {
      method: 'POST',
      body: JSON.stringify({ verified_at: verifiedAt ?? null }),
    }),
  testingReviewList: (params: AdminReviewsQuery = {}) =>
    request<ReviewAdminData[]>(`/admin/testing/reviews${qs(params)}`),
  createTestingReview: (body: Record<string, unknown>) =>
    request<ReviewAdminData>('/admin/testing/reviews', { method: 'POST', body: JSON.stringify(body) }),
  patchTestingReview: (id: string, body: Record<string, unknown>) =>
    request<ReviewAdminData>(`/admin/testing/reviews/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  publishTestingReview: (id: string) =>
    request<ReviewAdminData>(`/admin/testing/reviews/${id}/publish`, { method: 'POST' }),

  /* ---------- subscribers ---------- */
  subscribers: (params: AdminSubscribersQuery = {}) =>
    request<SubscriberRowData[]>(`/admin/subscribers${qs(params)}`),
  subscriberStats: () => request<SubscriberStatsData>('/admin/subscribers/stats'),
  exportSubscribers: (params: Omit<AdminSubscribersQuery, 'page' | 'page_size'>) =>
    requestBlob(`/admin/subscribers/export.csv${qs(params)}`),
  resendSubscriberConfirmation: (id: string) =>
    request<{ status: string }>(`/admin/subscribers/${id}/resend`, { method: 'POST' }),
  unsubscribeSubscriber: (id: string) =>
    request<{ status: string }>(`/admin/subscribers/${id}/unsubscribe`, { method: 'POST' }),
  deleteSubscriber: (id: string) =>
    request<{ status: string }>(`/admin/subscribers/${id}`, { method: 'DELETE' }),

  /* ---------- campaigns ---------- */
  campaigns: (params: AdminCampaignsQuery = {}) =>
    request<CampaignData[]>(`/admin/campaigns${qs(params)}`),
  campaign: (id: string) => request<CampaignDetailData>(`/admin/campaigns/${id}`),
  createCampaign: (body: Record<string, unknown>) =>
    request<CampaignData>('/admin/campaigns', { method: 'POST', body: JSON.stringify(body) }),
  patchCampaign: (id: string, body: Record<string, unknown>) =>
    request<CampaignData>(`/admin/campaigns/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  testCampaign: (id: string, email: string) =>
    request<{ status: string }>(`/admin/campaigns/${id}/test`, {
      method: 'POST',
      body: JSON.stringify({ email }),
    }),
  sendCampaign: (id: string) =>
    request<{ status: string; total_recipients: number }>(`/admin/campaigns/${id}/send`, { method: 'POST' }),
  campaignPreviewUrl: (id: string) => `${BASE}/admin/campaigns/${id}/preview`,

  /* ---------- funnel and SEO ---------- */
  funnel: (days = 30) => request<FunnelData>(`/admin/analytics/funnel${qs({ days })}`),
  seoHealth: () => request<SeoHealthData>('/admin/seo/health'),
}
