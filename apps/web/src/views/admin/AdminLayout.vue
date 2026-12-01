<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { adminApi, setCsrfToken } from '@/api/client'
import type { AdminMe } from '@/types/api'
import { applyTheme, readTheme, type Theme } from '@/utils/theme'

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

const nav = [
  { to: '/admin', label: '概览', desc: '运营指标与审核日志' },
  { to: '/admin/review', label: '待审核', desc: '审核并发布情报' },
  { to: '/admin/sources', label: '数据源', desc: '采集状态与手动采集' },
  { to: '/admin/tasks', label: '任务', desc: '采集任务运行记录' },
  { to: '/admin/reports', label: '日报', desc: '生成并发布每日情报' },
]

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
    <aside class="sidebar admin-bar" :class="{ open: navOpen }" aria-label="管理导航">
      <RouterLink to="/admin" class="brand">
        <span class="brand-mark" aria-hidden="true">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
            <circle cx="12" cy="12" r="9" stroke-opacity=".5" />
            <circle cx="12" cy="12" r="4" />
            <path d="M12 12l7-5" stroke-linecap="round" />
          </svg>
        </span>
        <span class="brand-name">TECH RADAR<span>管理控制台</span></span>
      </RouterLink>

      <div class="nav-group-label">运营后台</div>
      <nav>
        <RouterLink
          v-for="(item, index) in nav"
          :key="item.to"
          :to="item.to"
          class="nav-link"
          active-class="is-active"
          :class="{ 'router-link-active': route.path === item.to }"
          @click="navOpen = false"
        >
          <span class="nav-index" aria-hidden="true">{{ String(index + 1).padStart(2, '0') }}</span>
          {{ item.label }}
          <span v-if="item.to === '/admin/review' && me" class="nav-badge">审核</span>
        </RouterLink>
      </nav>

      <div class="sidebar-foot">
        <p>后台操作均写入审核日志，请谨慎发布。</p>
        <RouterLink to="/" class="back-link">返回前台 →</RouterLink>
      </div>
    </aside>

    <div class="main">
      <header class="topbar">
        <button class="icon-btn mobile-nav-toggle" type="button" aria-label="打开管理导航" @click="navOpen = !navOpen">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 7h16M4 12h16M4 17h16" stroke-linecap="round" /></svg>
        </button>
        <div class="admin-heading">
          <strong>{{ current.label }}</strong>
          <span>{{ current.desc }}</span>
        </div>
        <div class="topbar-actions">
          <span class="chip">{{ me?.role === 'admin' ? '管理员' : me?.role ?? '读取中' }}</span>
          <span class="operator">{{ me?.email ?? '正在读取会话…' }}</span>
          <button
            class="icon-btn theme-toggle"
            type="button"
            :aria-label="theme === 'dark' ? '切换到白天模式' : '切换到黑夜模式'"
            :title="theme === 'dark' ? '切换到白天模式' : '切换到黑夜模式'"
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
            {{ loggingOut ? '退出中…' : '退出登录' }}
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
