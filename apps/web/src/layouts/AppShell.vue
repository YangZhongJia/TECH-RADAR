<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import BackToTop from '@/components/BackToTop.vue'
import SearchDialog from '@/components/SearchDialog.vue'
import LanguageMenu from '@/components/LanguageMenu.vue'
import LikeButton from '@/components/LikeButton.vue'
import { useScrolled } from '@/composables/useScrolled'
import { testingChannelEnabled } from '@/utils/features'
import { locales, localeSignal, setLocale, t } from '@/utils/i18n'
import { applyTheme, readTheme, type Theme } from '@/utils/theme'

const route = useRoute()
const navOpen = ref(false)
const searchOpen = ref(false)
const theme = ref<Theme>('dark')
const scrolled = useScrolled(24)

// Primary row = the channel plus the live data boards. The rest stays one
// click away in 更多; nothing is deleted and every route keeps working.
type NavItem = { to: string; label: string; fallback: string; icon: string }

// The testing channel is unfinished, so its three entries only render when
// VITE_FEATURE_TESTING allows it. The rest of the primary row is unaffected.
const nav: NavItem[] = [
  ...(testingChannelEnabled
    ? [
        { to: '/testing', label: 'nav.testing', fallback: '测试 AI', icon: 'flask' },
        { to: '/testing/tools', label: 'nav.tools', fallback: '工具库', icon: 'book' },
        { to: '/testing/reviews', label: 'nav.reviews', fallback: '实测', icon: 'review' },
      ]
    : []),
  { to: '/rankings', label: 'nav.rankings', fallback: '排行榜', icon: 'trophy' },
  { to: '/agents', label: 'nav.agents', fallback: 'AI Agent', icon: 'bot' },
  { to: '/models', label: 'nav.models', fallback: '大模型', icon: 'chip' },
]

const secondaryNav = [
  { to: '/', label: 'nav.home', fallback: '首页', icon: 'home' },
  { to: '/daily', label: 'nav.daily', fallback: '每日情报', icon: 'newspaper' },
  { to: '/projects', label: 'nav.projects', fallback: 'GitHub 项目', icon: 'github' },
  { to: '/topics', label: 'nav.topics', fallback: '主题榜', icon: 'grid' },
  { to: '/compare', label: 'nav.compare', fallback: '项目对比', icon: 'columns' },
  { to: '/submit', label: 'nav.submit', fallback: '提交项目', icon: 'plus' },
  { to: '/token-plans', label: 'nav.tokenPlans', fallback: 'Token 套餐榜', icon: 'coins' },
  { to: '/projects?category=developer_tools', label: 'nav.devTest', fallback: '开发与测试', icon: 'wrench', match: 'developer_tools' },
  { to: '/projects?category=product_design', label: 'nav.productDesign', fallback: '产品设计', icon: 'pen', match: 'product_design' },
]

const activeLocale = computed(() => localeSignal.value)

const today = computed(() =>
  new Intl.DateTimeFormat(localeSignal.value, {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    weekday: 'short',
  }).format(new Date()),
)

function isActive(item: { to: string; match?: string }) {
  const [path, query] = item.to.split('?')
  if (path !== route.path) return false
  if (!query) {
    // A plain path only wins when no category filter is active on the same path.
    return !(path === '/projects' && route.query.category)
  }
  const category = new URLSearchParams(query).get('category')
  return route.query.category === category
}

function onKey(event: KeyboardEvent) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    searchOpen.value = true
  }
  if (event.key === 'Escape') {
    moreOpen.value = false
    navOpen.value = false
  }
}

function toggleTheme() {
  theme.value = theme.value === 'dark' ? 'light' : 'dark'
  applyTheme(theme.value)
}

// The sticky nav strip above can change height (wrapped labels, a locale with
// longer words), so its measured height drives the top bar's sticky offset.
const navRef = ref<HTMLElement | null>(null)

// One sweep of the nav rule on every navigation, matching the search field's
// focus line: picking a tab should feel like the bar acknowledges the choice.
// `fullPath` rather than `path` so a category link such as
// /projects?category=… counts as its own move. Bumping a key remounts the
// element so the CSS animation replays; re-adding a class would need a forced
// reflow to restart it.
const ruleSweep = ref(0)
// 更多 menu: PRD 3.2 keeps Token 套餐榜 / 开发与测试 / 产品设计 off the primary
// row. It closes on navigation, on an outside click and on Escape.
const moreOpen = ref(false)

function onOutsideClick(event: MouseEvent) {
  if (moreOpen.value && !(event.target as Element | null)?.closest('.nav-more')) moreOpen.value = false
}

watch(
  () => route.fullPath,
  () => {
    ruleSweep.value += 1
    moreOpen.value = false
    navOpen.value = false
  },
  { immediate: true },
)

onMounted(() => {
  window.addEventListener('keydown', onKey)
  document.addEventListener('click', onOutsideClick)
  const nav = navRef.value
  if (nav) {
    const sync = () =>
      document.documentElement.style.setProperty('--sidebar-h', `${nav.offsetHeight}px`)
    sync()
    new ResizeObserver(sync).observe(nav)
  }
  theme.value = readTheme()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  document.removeEventListener('click', onOutsideClick)
})
</script>

<template>
  <div class="shell">
    <aside ref="navRef" class="sidebar" :class="{ open: navOpen }" :aria-label="t('shell.mainNav')">
      <span :key="ruleSweep" class="sidebar-sweep" aria-hidden="true"></span>
      <RouterLink to="/" class="brand" @click="navOpen = false">
        <span class="brand-mark" aria-hidden="true">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
            <circle cx="12" cy="12" r="9" stroke-opacity=".5" />
            <circle cx="12" cy="12" r="4" />
            <path d="M12 12l7-5" stroke-linecap="round" />
          </svg>
        </span>
        <span class="brand-name">TECH RADAR<span>{{ t('shell.tagline') }}</span></span>
      </RouterLink>

      <nav>
        <RouterLink
          v-for="item in nav"
          :key="item.to"
          :to="item.to"
          class="nav-link"
          :class="{ 'is-active': isActive(item) }"
          @click="navOpen = false"
        >
          <span class="nav-icon" aria-hidden="true">
            <svg v-if="item.icon === 'home'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 10.5 12 3l9 7.5" stroke-linecap="round" stroke-linejoin="round" /><path d="M5.5 9.5V21h13V9.5" stroke-linecap="round" /></svg>
            <svg v-else-if="item.icon === 'flask'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M9 3h6M10 3v6.2L5.4 18a2 2 0 0 0 1.8 3h9.6a2 2 0 0 0 1.8-3L14 9.2V3" stroke-linecap="round" stroke-linejoin="round" /><path d="M7.4 15.2h9.2" stroke-linecap="round" /></svg>
            <svg v-else-if="item.icon === 'book'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5V5.5Z" stroke-linejoin="round" /><path d="M4 18a2 2 0 0 1 2-2h14" stroke-linecap="round" /></svg>
            <svg v-else-if="item.icon === 'review'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="4" y="3" width="16" height="18" rx="2" /><path d="M8 8h8M8 11.5h5" stroke-linecap="round" /><path d="m8.6 16.4 1.4 1.4 2.8-2.8" stroke-linecap="round" stroke-linejoin="round" /></svg>
            <svg v-else-if="item.icon === 'newspaper'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="5" width="14" height="15" rx="2" /><path d="M17 9h4v9a2 2 0 0 1-2 2h-2" /><path d="M6.5 9h7M6.5 12.5h7M6.5 16h4" stroke-linecap="round" /></svg>
            <svg v-else-if="item.icon === 'trophy'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M7 4h10v4a5 5 0 0 1-10 0V4Z" /><path d="M7 5H4v2a3 3 0 0 0 3 3M17 5h3v2a3 3 0 0 1-3 3" stroke-linecap="round" /><path d="M12 13v4M9 20h6" stroke-linecap="round" /></svg>
            <svg v-else-if="item.icon === 'github'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M9 19c-4 1.2-4-2-5.5-2.5M15 21v-3.3a3 3 0 0 0-.8-2.3c2.6-.3 5.3-1.3 5.3-5.9a4.6 4.6 0 0 0-1.3-3.2 4.3 4.3 0 0 0-.1-3.2s-1-.3-3.4 1.3a11.6 11.6 0 0 0-6 0C6.3 2.8 5.3 3.1 5.3 3.1a4.3 4.3 0 0 0-.1 3.2A4.6 4.6 0 0 0 3.9 9.5c0 4.5 2.7 5.6 5.3 5.9a3 3 0 0 0-.8 2.3V21" stroke-linecap="round" stroke-linejoin="round" /></svg>
            <svg v-else-if="item.icon === 'bot'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="4" y="8" width="16" height="11" rx="3" /><path d="M12 4v4M8.5 13h.01M15.5 13h.01" stroke-linecap="round" /><path d="M9.5 16.5h5" stroke-linecap="round" /></svg>
            <svg v-else-if="item.icon === 'coins'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><ellipse cx="12" cy="7" rx="7" ry="3" /><path d="M5 7v5c0 1.7 3.1 3 7 3s7-1.3 7-3V7" /><path d="M5 12v5c0 1.7 3.1 3 7 3s7-1.3 7-3v-5" /></svg>
            <svg v-else-if="item.icon === 'chip'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="7" y="7" width="10" height="10" rx="2" /><path d="M10 3v3M14 3v3M10 18v3M14 18v3M3 10h3M3 14h3M18 10h3M18 14h3" stroke-linecap="round" /></svg>
            <svg v-else-if="item.icon === 'grid'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="4" y="4" width="7" height="7" rx="1.5" /><rect x="13" y="4" width="7" height="7" rx="1.5" /><rect x="4" y="13" width="7" height="7" rx="1.5" /><rect x="13" y="13" width="7" height="7" rx="1.5" /></svg>
            <svg v-else-if="item.icon === 'columns'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3.5" y="5" width="7.5" height="14" rx="1.5" /><rect x="13" y="5" width="7.5" height="14" rx="1.5" /></svg>
            <svg v-else-if="item.icon === 'wrench'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M14.5 6.5a4 4 0 0 0 5 5L9 22l-4-4L15.5 7.5" stroke-linecap="round" stroke-linejoin="round" /><path d="M18 3l3 3-2 2-3-3 2-2Z" stroke-linejoin="round" /></svg>
            <svg v-else-if="item.icon === 'pen'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 20l4-1 11-11-3-3L5 16l-1 4Z" stroke-linejoin="round" /><path d="M14 6l4 4" stroke-linecap="round" /></svg>
            <svg v-else-if="item.icon === 'plus'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="8.5" /><path d="M12 8v8M8 12h8" stroke-linecap="round" /></svg>
            <svg v-else width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9" /><path d="M12 11v6M12 7.5h.01" stroke-linecap="round" /></svg>
          </span>
          {{ t(item.label) === item.label ? item.fallback : t(item.label) }}
        </RouterLink>
      </nav>

      <div class="nav-more">
        <button
          class="nav-link nav-more-trigger"
          type="button"
          aria-haspopup="true"
          :aria-expanded="moreOpen"
          @click.stop="moreOpen = !moreOpen"
        >
          {{ t('shell.more') }}
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path d="m6 9 6 6 6-6" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
        </button>
        <div v-if="moreOpen" class="nav-more-panel" role="menu">
          <RouterLink
            v-for="item in secondaryNav"
            :key="item.to"
            :to="item.to"
            class="nav-more-link"
            :class="{ 'is-active': isActive(item) }"
            role="menuitem"
            @click="moreOpen = false"
          >
            {{ t(item.label) === item.label ? item.fallback : t(item.label) }}
          </RouterLink>
        </div>
      </div>

      <div class="sidebar-foot">
        <p>{{ t('shell.sideSources') }}</p>
        <p style="margin-top: 6px">{{ t('shell.sideReview') }}</p>
      </div>
    </aside>

    <div class="main">
      <header class="topbar" :class="{ 'is-scrolled': scrolled }">
        <button class="icon-btn mobile-nav-toggle" :aria-label="t('shell.openNav')" @click="navOpen = !navOpen">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 7h16M4 12h16M4 17h16" stroke-linecap="round" /></svg>
        </button>
        <button class="search-trigger" type="button" @click="searchOpen = true">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7" /><path d="m16.5 16.5 4 4" stroke-linecap="round" /></svg>
          <span class="search-label">{{ t('shell.searchPlaceholder') }}</span>
          <kbd>Ctrl K</kbd>
        </button>
        <div class="topbar-actions">
          <span class="chip">{{ today }}</span>
          <LanguageMenu />
          <RouterLink class="icon-btn" to="/about">{{ t('shell.about') }}</RouterLink>
          <button
            class="icon-btn theme-toggle"
            type="button"
            :aria-label="theme === 'dark' ? t('shell.themeToLight') : t('shell.themeToDark')"
            :title="theme === 'dark' ? t('shell.themeToLight') : t('shell.themeToDark')"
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
          <LikeButton />
        </div>
      </header>

      <main>
        <slot />
      </main>

      <footer class="site-foot">
        <div class="site-foot-inner">
          <div>
            <h4>TECH RADAR</h4>
            <p>{{ t('shell.footIntro') }}</p>
          </div>
          <div>
            <h4>{{ t('shell.footBrowse') }}</h4>
            <ul>
              <li><RouterLink to="/daily">{{ t('nav.daily') }}</RouterLink></li>
              <li><RouterLink to="/rankings">{{ t('nav.rankings') }}</RouterLink></li>
              <li><RouterLink to="/projects">{{ t('nav.projects') }}</RouterLink></li>
              <li><RouterLink to="/agents">AI Agent</RouterLink></li>
              <li><RouterLink to="/models">{{ t('nav.models') }}</RouterLink></li>
              <li><RouterLink to="/topics">{{ t('nav.topics') }}</RouterLink></li>
              <li><RouterLink to="/compare">{{ t('nav.compare') }}</RouterLink></li>
            </ul>
          </div>
          <div>
            <h4>{{ t('shell.footSources') }}</h4>
            <ul>
              <li><a href="https://github.com" target="_blank" rel="noopener noreferrer">GitHub</a></li>
              <li><a href="https://huggingface.co" target="_blank" rel="noopener noreferrer">Hugging Face</a></li>
              <li><a href="https://news.ycombinator.com" target="_blank" rel="noopener noreferrer">Hacker News</a></li>
              <li><a href="https://arxiv.org" target="_blank" rel="noopener noreferrer">arXiv</a></li>
              <li><a href="https://www.swebench.com" target="_blank" rel="noopener noreferrer">SWE-bench</a></li>
            </ul>
          </div>
          <div>
            <h4>{{ t('shell.footServices') }}</h4>
            <ul>
              <li><RouterLink to="/about">{{ t('shell.svcAbout') }}</RouterLink></li>
              <li><RouterLink to="/about#sources">{{ t('shell.footCompliance') }}</RouterLink></li>
              <li><RouterLink to="/about#terms">{{ t('shell.svcTerms') }}</RouterLink></li>
              <li><RouterLink to="/about#privacy">{{ t('shell.svcPrivacy') }}</RouterLink></li>
              <li><RouterLink to="/about#contact">{{ t('shell.footContact') }}</RouterLink></li>
              <li><RouterLink to="/feedback">{{ t('shell.svcFeedback') }}</RouterLink></li>
              <li><a href="/sitemap.xml" target="_blank" rel="noopener noreferrer">{{ t('shell.svcSitemap') }}</a></li>
            </ul>
          </div>
          <div>
            <h4>{{ t('lang.label') }}</h4>
            <ul>
              <li v-for="option in locales" :key="option.code">
                <a
                  href="#"
                  :class="{ 'is-current': option.code === activeLocale }"
                  :aria-current="option.code === activeLocale ? 'true' : undefined"
                  @click.prevent="setLocale(option.code)"
                >{{ option.name }}</a>
              </li>
            </ul>
          </div>
        </div>
        <p class="foot-note">{{ t('shell.footNote') }}</p>
      </footer>
    </div>

    <BackToTop />
    <SearchDialog :open="searchOpen" @close="searchOpen = false" />
  </div>
</template>

<style scoped>
/* Clear over the hero, frosted once the page moves. The blur lives on a fading
   overlay because backdrop-filter does not interpolate reliably; animating the
   overlay's opacity cross-fades the whole frosted layer instead. */
.topbar {
  /* The nav strip above is sticky; the bar parks directly beneath it, so the
     frosted state stays observable however far the page scrolls. */
  position: sticky;
  top: var(--sidebar-h, 0px);
  z-index: 30;
  border-bottom-color: transparent;
  transition: border-bottom-color 0.3s ease;
}

.topbar::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -1;
  background: color-mix(in srgb, var(--surface) 62%, transparent);
  backdrop-filter: blur(18px) saturate(140%);
  -webkit-backdrop-filter: blur(18px) saturate(140%);
  opacity: 0;
  transition: opacity 0.3s ease;
  pointer-events: none;
}

.topbar.is-scrolled {
  border-bottom-color: color-mix(in srgb, var(--border) 70%, transparent);
}

.topbar.is-scrolled::before {
  opacity: 1;
}

@media (prefers-reduced-motion: reduce) {
  .topbar,
  .topbar::before {
    transition: none;
  }
}

/* The nav rule, lit once on arrival at the home page. Same gradient and
   centre-out growth as the search field's focus line, so the two read as one
   gesture rather than two effects. It sits on the strip's existing border, so
   the rule never changes the strip's height. */
.sidebar-sweep {
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 2px;
  background: linear-gradient(
    90deg,
    transparent,
    var(--accent) 18%,
    var(--accent) 82%,
    transparent
  );
  transform: scaleX(0);
  transform-origin: center;
  pointer-events: none;
  animation: nav-rule-sweep 0.9s ease-out both;
}

@keyframes nav-rule-sweep {
  0% {
    transform: scaleX(0);
    opacity: 0;
  }
  18% {
    opacity: 1;
  }
  62% {
    transform: scaleX(1);
    opacity: 1;
  }
  100% {
    transform: scaleX(1);
    opacity: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .sidebar-sweep {
    animation: none;
    opacity: 0;
  }
}

/* ---------- 更多 (secondary entries) ---------- */

.nav-more {
  position: relative;
  flex: none;
}

.nav-more-trigger {
  border: 0;
  background: none;
  font: inherit;
  cursor: pointer;
}

.nav-more-trigger svg {
  opacity: 0.7;
  transition: transform 180ms ease;
}

.nav-more-trigger[aria-expanded='true'] svg {
  transform: rotate(180deg);
}

.nav-more-panel {
  position: absolute;
  top: calc(100% + 8px);
  right: 0;
  z-index: 60;
  display: grid;
  gap: 2px;
  min-width: 168px;
  padding: 6px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
  box-shadow: var(--shadow);
}

.nav-more-link {
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  color: var(--muted);
  font-size: 13.5px;
  white-space: nowrap;
}

.nav-more-link:hover,
.nav-more-link.is-active {
  color: var(--fg);
  background: var(--accent-soft);
}
</style>
