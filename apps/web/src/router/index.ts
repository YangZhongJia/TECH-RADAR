import { createRouter, createWebHistory } from 'vue-router'
import { adminApi, setCsrfToken } from '@/api/client'

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior(to, _from, saved) {
    if (saved) return saved
    if (to.hash) return { el: to.hash, top: 90 }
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
    { path: '/models/:slug', name: 'model-detail', component: () => import('@/views/ModelDetailView.vue') },
    { path: '/intelligence/:slug', name: 'intelligence-detail', component: () => import('@/views/IntelligenceDetailView.vue') },
    { path: '/topics', name: 'topics', component: () => import('@/views/TopicsView.vue') },
    { path: '/topics/:key', name: 'topic-detail', component: () => import('@/views/TopicDetailView.vue') },
    { path: '/compare', name: 'compare', component: () => import('@/views/CompareView.vue') },
    { path: '/search', name: 'search', component: () => import('@/views/SearchView.vue') },
    { path: '/methodology', name: 'methodology', component: () => import('@/views/MethodologyView.vue') },
    { path: '/about', name: 'about', component: () => import('@/views/AboutView.vue') },
    { path: '/submit', name: 'submit', component: () => import('@/views/SubmitView.vue') },
    { path: '/admin/login', name: 'admin-login', component: () => import('@/views/admin/AdminLogin.vue') },
    { path: '/admin', name: 'admin', component: () => import('@/views/admin/AdminLayout.vue'), meta: { requiresAuth: true }, children: [
      { path: '', name: 'admin-overview', component: () => import('@/views/admin/AdminOverview.vue') },
      { path: 'review', name: 'admin-review', component: () => import('@/views/admin/AdminReview.vue') },
      { path: 'sources', name: 'admin-sources', component: () => import('@/views/admin/AdminSources.vue') },
      { path: 'tasks', name: 'admin-tasks', component: () => import('@/views/admin/AdminTasks.vue') },
      { path: 'reports', name: 'admin-reports', component: () => import('@/views/admin/AdminReports.vue') },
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
  const titles: Record<string, string> = {
    home: '首页',
    daily: '每日情报',
    'daily-detail': '每日情报',
    projects: 'GitHub 项目',
    'project-detail': '项目详情',
    rankings: '排行榜',
    agents: 'AI Agent',
    'agent-detail': 'Agent 详情',
    models: '大模型',
    'model-detail': '模型详情',
    'intelligence-detail': '情报详情',
    topics: '主题榜',
    'topic-detail': '主题榜',
    compare: '项目对比',
    search: '全站搜索',
    methodology: '算法与数据口径',
    about: '关于与数据说明',
    submit: '提交开源项目',
    admin: '管理后台',
  }
  const label = titles[String(to.name ?? '')] ?? ''
  document.title = label ? `${label} · TECH RADAR` : 'TECH RADAR'
})

export default router
