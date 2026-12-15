<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { adminApi, setCsrfToken } from '@/api/client'
import type { AdminMe } from '@/types/api'
import { testingChannelEnabled } from '@/utils/features'
import { applyTheme, readTheme, type Theme } from '@/utils/theme'
import { t } from '@/utils/i18n'

const route = useRoute()
const router = useRouter()

const me = ref<AdminMe | null>(null)
const loggingOut = ref(false)
const navOpen = ref(false)
const theme = ref<Theme>('dark')

function toggleTheme() {
  theme.value = theme.value === 'dark' ? 'light' : 'dark'
  applyTheme(theme.value)
}

const navGroups = ([
  {
    labelKey: 'admin.groupContent',
    items: [
      { to: '/admin/testing/tools', labelKey: 'admin.navTestingTools', descKey: 'admin.navTestingToolsDesc' },
      { to: '/admin/testing/reviews', labelKey: 'admin.navTestingReviews', descKey: 'admin.navTestingReviewsDesc' },
      { to: '/admin/reports', labelKey: 'admin.navReports', descKey: 'admin.navReportsDesc' },
      { to: '/admin/review', labelKey: 'admin.navReview', descKey: 'admin.navReviewDesc' },
      { to: '/admin/items', labelKey: 'admin.navItems', descKey: 'admin.navItemsDesc' },
    ],
  },
  {
    labelKey: 'admin.groupGrowth',
    items: [
      { to: '/admin/subscribers', labelKey: 'admin.navSubscribers', descKey: 'admin.navSubscribersDesc' },
      { to: '/admin/campaigns', labelKey: 'admin.navCampaigns', descKey: 'admin.navCampaignsDesc' },
      { to: '/admin/funnel', labelKey: 'admin.navFunnel', descKey: 'admin.navFunnelDesc' },
    ],
  },
  {
    labelKey: 'admin.groupOps',
    items: [
      { to: '/admin', labelKey: 'admin.navOverview', descKey: 'admin.navOverviewDesc' },
      { to: '/admin/sources', labelKey: 'admin.navSources', descKey: 'admin.navSourcesDesc' },
      { to: '/admin/tasks', labelKey: 'admin.navTasks', descKey: 'admin.navTasksDesc' },
      { to: '/admin/feedback', labelKey: 'admin.navFeedback', descKey: 'admin.navFeedbackDesc' },
    ],
  },
  {
    labelKey: 'admin.groupSystem',
    items: [
      { to: '/admin/analytics', labelKey: 'admin.navAnalytics', descKey: 'admin.navAnalyticsDesc' },
      { to: '/admin/seo', labelKey: 'admin.navSeo', descKey: 'admin.navSeoDesc' },
      { to: '/admin/dashboard', labelKey: 'admin.navDashboard', descKey: 'admin.navDashboardDesc' },
    ],
  },
] as const).map((group) => ({
  ...group,
  // Testing screens are hidden while the channel is unfinished; the routes
  // are gated by the same flag, so the links cannot lead to a dead page.
  items: group.items.filter((item) => testingChannelEnabled || !item.to.startsWith('/admin/testing')),
}))

const nav = navGroups.flatMap((group) => group.items)

const current = computed(() => nav.find((item) => item.to === route.path) ?? nav[0])

onMounted(async () => {
  theme.value = readTheme()
  try {
    const res = await adminApi.me()
    me.value = res.data
    setCsrfToken(res.data.csrf_token)
  } catch {
    setCsrfToken(null)
    router.replace({ name: 'admin-login', query: { redirect: route.fullPath } })
  }
})

async function logout() {
  if (loggingOut.value) return
  loggingOut.value = true
  try {
    await adminApi.logout()
  } catch {
    // 会话可能已过期，仍回到登录页
  } finally {
    setCsrfToken(null)
    loggingOut.value = false
    router.push('/admin/login')
  }
}
</script>

<template>
  <div class="shell">
    <aside class="sidebar admin-bar" :class="{ open: navOpen }" :aria-label="t('admin.navLabel')">
      <RouterLink to="/admin" class="brand">
        <span class="brand-mark" aria-hidden="true">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
            <circle cx="12" cy="12" r="9" stroke-opacity=".5" />
            <circle cx="12" cy="12" r="4" />
            <path d="M12 12l7-5" stroke-linecap="round" />
          </svg>
        </span>
        <span class="brand-name">TECH RADAR<span>{{ t('admin.console') }}</span></span>
      </RouterLink>

      <nav>
        <template v-for="group in navGroups" :key="group.labelKey">
          <span class="nav-group">{{ t(group.labelKey) }}</span>
          <RouterLink
            v-for="item in group.items"
            :key="item.to"
            :to="item.to"
            class="nav-link"
            active-class="is-active"
            :class="{ 'router-link-active': route.path === item.to }"
            @click="navOpen = false"
          >
            <span class="nav-index" aria-hidden="true">{{ String(nav.indexOf(item) + 1).padStart(2, '0') }}</span>
            {{ t(item.labelKey) }}
            <span v-if="item.to === '/admin/review' && me" class="nav-badge">{{ t('admin.navBadgeReview') }}</span>
          </RouterLink>
        </template>
      </nav>

      <div class="sidebar-foot">
        <p>{{ t('admin.footNote') }}</p>
        <RouterLink to="/" class="back-link">{{ t('admin.backToSite') }}</RouterLink>
      </div>
    </aside>

    <div class="main">
      <header class="topbar">
        <button class="icon-btn mobile-nav-toggle" type="button" :aria-label="t('admin.openNav')" @click="navOpen = !navOpen">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 7h16M4 12h16M4 17h16" stroke-linecap="round" /></svg>
        </button>
        <div class="admin-heading">
          <strong>{{ t(current.labelKey) }}</strong>
          <span>{{ t(current.descKey) }}</span>
        </div>
        <div class="topbar-actions">
          <span class="chip">{{ me?.role === 'admin' ? t('admin.roleAdmin') : me?.role ?? t('admin.reading') }}</span>
          <span class="operator">{{ me?.email ?? t('admin.sessionReading') }}</span>
          <button
            class="icon-btn theme-toggle"
            type="button"
            :aria-label="theme === 'dark' ? t('admin.toLight') : t('admin.toDark')"
            :title="theme === 'dark' ? t('admin.toLight') : t('admin.toDark')"
            @click="toggleTheme"
          >
            <svg v-if="theme === 'dark'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
              <circle cx="12" cy="12" r="4.2" />
              <path d="M12 2.5v2.2M12 19.3v2.2M4.2 4.2l1.6 1.6M18.2 18.2l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.2 19.8l1.6-1.6M18.2 5.8l1.6-1.6" stroke-linecap="round" />
            </svg>
            <svg v-else width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
              <path d="M20.5 14.2A8.6 8.6 0 0 1 9.8 3.5 8.7 8.7 0 1 0 20.5 14.2Z" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </button>
          <button class="icon-btn" type="button" :disabled="loggingOut" @click="logout">
            {{ loggingOut ? t('admin.loggingOut') : t('admin.logout') }}
          </button>
        </div>
      </header>

      <main>
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style scoped>
.nav-group {
  flex: none;
  margin-left: 4px;
  padding: 0 4px 0 10px;
  border-left: 1px solid var(--border);
  color: var(--muted-dim);
  font-size: 10px;
  letter-spacing: 0.1em;
  white-space: nowrap;
}

.nav-group:first-child {
  margin-left: 0;
  border-left: 0;
  padding-left: 2px;
}

.nav-index {
  width: 20px;
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--muted-dim);
  letter-spacing: 0.04em;
}

.nav-link.router-link-active .nav-index {
  color: var(--accent);
}

.nav-badge {
  margin-left: auto;
  font-size: 10px;
  color: var(--muted-dim);
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 0 6px;
}

.admin-heading {
  display: flex;
  align-items: baseline;
  gap: 10px;
  min-width: 0;
}

.admin-heading strong {
  font-size: 14.5px;
  font-weight: 620;
  white-space: nowrap;
}

.admin-heading span {
  color: var(--muted);
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.operator {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--muted);
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.back-link {
  display: inline-block;
  margin-top: 8px;
  color: var(--cyan);
}

.icon-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

@media (max-width: 900px) {
  .admin-heading span {
    display: none;
  }

  .operator {
    display: none;
  }
}
</style>
