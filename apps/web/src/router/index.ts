import { watch } from 'vue'
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { adminApi, setCsrfToken } from '@/api/client'
import { getAttribution } from '@/utils/attribution'
import { testingChannelEnabled } from '@/utils/features'
import { localeSignal, t } from '@/utils/i18n'

// Unfinished channel: gated by VITE_FEATURE_TESTING (see utils/features).
const testingRoutes: RouteRecordRaw[] = testingChannelEnabled
  ? [
      { path: '/testing', name: 'testing-hub', component: () => import('@/views/testing/TestingHubView.vue') },
      { path: '/testing/tools', name: 'testing-tools', component: () => import('@/views/testing/TestingToolsView.vue') },
      {
        path: '/testing/tools/:slug',
        name: 'testing-tool-detail',
        component: () => import('@/views/testing/TestingToolDetailView.vue'),
      },
      { path: '/testing/reviews', name: 'testing-reviews', component: () => import('@/views/testing/TestingReviewsView.vue') },
      {
        path: '/testing/reviews/:slug',
        name: 'testing-review-detail',
        component: () => import('@/views/testing/TestingReviewDetailView.vue'),
      },
      { path: '/subscribe', name: 'subscribe', component: () => import('@/views/testing/SubscribeView.vue') },
      {
        path: '/subscribe/confirm',
        name: 'subscribe-confirm',
        component: () => import('@/views/testing/SubscribeConfirmView.vue'),
      },
      {
        path: '/subscribe/confirmed',
        name: 'subscribe-confirmed',
        component: () => import('@/views/testing/SubscribeStatusView.vue'),
        props: { mode: 'confirmed' },
      },
      {
        path: '/subscribe/unsubscribed',
        name: 'subscribe-unsubscribed',
        component: () => import('@/views/testing/SubscribeStatusView.vue'),
        props: { mode: 'unsubscribed' },
      },
      {
        path: '/subscribe/preferences',
        name: 'subscribe-preferences',
        component: () => import('@/views/testing/SubscribePreferencesView.vue'),
      },
    ]
  : []

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior(to, _from, saved) {
    if (saved) return saved
    // The subscribe links carry a raw token in the fragment; it is not a DOM id.
    if (to.hash && !to.path.startsWith('/subscribe/')) return { el: to.hash, top: 90 }
    return { top: 0 }
  },
  routes: [
    { path: '/', name: 'home', component: () => import('@/views/HomeView.vue') },
    { path: '/daily', name: 'daily', component: () => import('@/views/DailyView.vue') },
    { path: '/daily/:date', name: 'daily-detail', component: () => import('@/views/DailyDetailView.vue') },
    { path: '/projects', name: 'projects', component: () => import('@/views/ProjectsView.vue') },
    { path: '/projects/:slug', name: 'project-detail', component: () => import('@/views/ProjectDetailView.vue') },
    { path: '/rankings', name: 'rankings', component: () => import('@/views/RankingsView.vue') },
    { path: '/agents', name: 'agents', component: () => import('@/views/AgentsView.vue') },
    { path: '/agents/:slug', name: 'agent-detail', component: () => import('@/views/AgentDetailView.vue') },
    { path: '/models', name: 'models', component: () => import('@/views/ModelsView.vue') },
    { path: '/token-plans', name: 'token-plans', component: () => import('@/views/ModelPricesView.vue') },
    { path: '/models/:slug', name: 'model-detail', component: () => import('@/views/ModelDetailView.vue') },
    { path: '/intelligence/:slug', name: 'intelligence-detail', component: () => import('@/views/IntelligenceDetailView.vue') },
    { path: '/topics', name: 'topics', component: () => import('@/views/TopicsView.vue') },
    { path: '/topics/:key', name: 'topic-detail', component: () => import('@/views/TopicDetailView.vue') },
    { path: '/compare', name: 'compare', component: () => import('@/views/CompareView.vue') },
    { path: '/search', name: 'search', component: () => import('@/views/SearchView.vue') },
    // The ranking weights and normalisation rules are internal: the page is
    // intentionally unreachable so a direct URL cannot surface them.
    { path: '/methodology', redirect: { name: 'not-found' } },
    { path: '/about', name: 'about', component: () => import('@/views/AboutView.vue') },
    { path: '/submit', name: 'submit', component: () => import('@/views/SubmitView.vue') },
    { path: '/feedback', name: 'feedback', component: () => import('@/views/FeedbackView.vue') },
    ...testingRoutes,
    { path: '/admin/login', name: 'admin-login', component: () => import('@/views/admin/AdminLogin.vue') },
    { path: '/admin', name: 'admin', component: () => import('@/views/admin/AdminLayout.vue'), meta: { requiresAuth: true }, children: [
      { path: '', name: 'admin-overview', component: () => import('@/views/admin/AdminOverview.vue') },
      { path: 'review', name: 'admin-review', component: () => import('@/views/admin/AdminReview.vue') },
      { path: 'items', name: 'admin-items', component: () => import('@/views/admin/AdminItems.vue') },
      { path: 'sources', name: 'admin-sources', component: () => import('@/views/admin/AdminSources.vue') },
      { path: 'tasks', name: 'admin-tasks', component: () => import('@/views/admin/AdminTasks.vue') },
      { path: 'dashboard', name: 'admin-dashboard', component: () => import('@/views/admin/AdminDashboard.vue') },
      { path: 'analytics', name: 'admin-analytics', component: () => import('@/views/admin/AdminAnalytics.vue') },
      { path: 'feedback', name: 'admin-feedback', component: () => import('@/views/admin/AdminFeedback.vue') },
      { path: 'reports', name: 'admin-reports', component: () => import('@/views/admin/AdminReports.vue') },
      ...(testingChannelEnabled
        ? [
            {
              path: 'testing/tools',
              name: 'admin-testing-tools',
              component: () => import('@/views/admin/AdminTestingTools.vue'),
            },
            {
              path: 'testing/reviews',
              name: 'admin-testing-reviews',
              component: () => import('@/views/admin/AdminTestingReviews.vue'),
            },
          ]
        : []),
      { path: 'subscribers', name: 'admin-subscribers', component: () => import('@/views/admin/AdminSubscribers.vue') },
      { path: 'campaigns', name: 'admin-campaigns', component: () => import('@/views/admin/AdminCampaigns.vue') },
      { path: 'funnel', name: 'admin-funnel', component: () => import('@/views/admin/AdminFunnel.vue') },
      { path: 'seo', name: 'admin-seo', component: () => import('@/views/admin/AdminSeo.vue') },
    ] },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue') },
  ],
})

router.beforeEach(async (to) => {
  if (!to.meta.requiresAuth) return true
  try {
    const me = await adminApi.me()
    setCsrfToken(me.data.csrf_token)
    return true
  } catch {
    return { name: 'admin-login', query: { redirect: to.fullPath } }
  }
})

router.afterEach((to) => {
  // Capture first-touch UTM/referrer before any navigation rewrites the URL.
  if (!String(to.path).startsWith('/admin')) getAttribution()
  // One ping per public page render. Fire-and-forget: analytics must never delay
  // or break navigation, and the server dedupes by visitor per day.
  if (!String(to.path).startsWith('/admin')) {
    try {
      void fetch('/api/v1/pageviews', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: to.path }),
        keepalive: true,
      }).catch(() => {})
    } catch {
      // Ignore: a blocked request must not affect the page.
    }
  }

  applyTitle(String(to.name ?? ''))
})

// The document title is a translated string, so it has to follow the switcher.
function applyTitle(name: string): void {
  const key = titleKeys[name]
  const label = key ? t(key) : ''
  document.title = label ? `${label} · TECH RADAR` : 'TECH RADAR'
}

watch(localeSignal, () => applyTitle(String(router.currentRoute.value.name ?? '')))

const titleKeys: Record<string, string> = {
  home: 'title.home',
  daily: 'title.daily',
  'daily-detail': 'title.dailyDetail',
  projects: 'title.projects',
  'project-detail': 'title.projectDetail',
  rankings: 'title.rankings',
  agents: 'title.agents',
  'agent-detail': 'title.agentDetail',
  models: 'title.models',
  'token-plans': 'title.tokenPlans',
  'model-detail': 'title.modelDetail',
  'intelligence-detail': 'title.intelligenceDetail',
  topics: 'title.topics',
  'topic-detail': 'title.topicDetail',
  compare: 'title.compare',
  search: 'title.search',
  methodology: 'title.methodology',
  about: 'title.about',
  submit: 'title.submit',
  feedback: 'title.feedback',
  'testing-hub': 'title.testing',
  'testing-tools': 'title.testingTools',
  'testing-tool-detail': 'title.testingToolDetail',
  'testing-reviews': 'title.testingReviews',
  'testing-review-detail': 'title.testingReviewDetail',
  subscribe: 'title.subscribe',
  'subscribe-confirm': 'title.subscribeConfirm',
  'subscribe-confirmed': 'title.subscribeConfirmed',
  'subscribe-unsubscribed': 'title.subscribeUnsubscribed',
  'subscribe-preferences': 'title.subscribePreferences',
  admin: 'title.admin',
  'admin-analytics': 'title.adminAnalytics',
  'admin-testing-tools': 'title.adminTestingTools',
  'admin-testing-reviews': 'title.adminTestingReviews',
  'admin-subscribers': 'title.adminSubscribers',
  'admin-campaigns': 'title.adminCampaigns',
  'admin-funnel': 'title.adminFunnel',
  'admin-seo': 'title.adminSeo',
}

export default router
