<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { TestingOverviewData, ToolCardData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { useTilt } from '@/composables/useTilt'
import ReviewCard from '@/components/testing/ReviewCard.vue'
import SubscribeForm from '@/components/testing/SubscribeForm.vue'
import ToolCard from '@/components/testing/ToolCard.vue'
import { formatDate, formatNumber } from '@/utils/format'
import { t } from '@/utils/i18n'
import { usePageMeta, type PageMeta } from '@/utils/seo'

const loading = ref(true)
const error = ref<string | null>(null)
const overview = ref<TestingOverviewData | null>(null)
const preview = ref<ToolCardData[]>([])
// Same weighted-plate hero as the home page: pointer tilt, softened by damping.
const heroRef = ref<HTMLElement | null>(null)
useTilt(heroRef, { maxTilt: 7, lift: 8 })

const meta = computed<PageMeta | null>(() => {
  if (!overview.value) return null
  return {
    title: t('testing.heroTitle'),
    description: t('testing.heroSub'),
    jsonLd: {
      '@context': 'https://schema.org',
      '@type': 'CollectionPage',
      name: t('testing.heroTitle'),
      description: t('testing.heroSub'),
    },
  }
})

usePageMeta(meta)

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    const [hub, tools] = await Promise.all([
      api.testingOverview(),
      api.testingTools({ sort: 'score', page_size: 6 }),
    ])
    overview.value = hub.data
    preview.value = tools.data
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('testing.loadFailed')
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page">
    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />

    <template v-else-if="overview">
      <section ref="heroRef" class="hero testing-hero tilt">
        <div class="hero-glow" aria-hidden="true"></div>
        <div class="hero-media" aria-hidden="true">
          <picture>
            <source srcset="/media/earth.webp" type="image/webp" />
            <img src="/media/earth.png" alt="" width="1024" height="1024" decoding="async" />
          </picture>
        </div>
        <div class="hero-inner">
          <div class="hero-copy">
            <span class="chip accent">TECH RADAR · {{ t('nav.testing') }}</span>
            <h1 class="testing-hero-title">{{ t('testing.heroTitle') }}</h1>
            <p class="hero-sub">{{ t('testing.heroSub') }}</p>
            <div class="hero-actions">
              <RouterLink class="btn btn-primary" to="/testing/reviews">
                {{ t('testing.heroCtaReviews') }}
              </RouterLink>
              <RouterLink class="btn btn-ghost" to="/testing/tools">
                {{ t('testing.heroCtaTools') }}
              </RouterLink>
            </div>
          </div>

          <aside class="hero-stats" :aria-label="t('testing.heroTitle')">
            <div class="hero-stat">
              <strong class="hero-stat-value">{{ formatNumber(overview.total_tools) }}</strong>
              <span class="hero-stat-label">{{ t('testing.statTools') }}</span>
            </div>
            <div class="hero-stat">
              <strong class="hero-stat-value">{{ formatNumber(overview.total_reviews) }}</strong>
              <span class="hero-stat-label">{{ t('testing.statReviews') }}</span>
            </div>
            <div class="hero-stat">
              <strong class="hero-stat-value hero-stat-date">{{ formatDate(overview.last_verified_at) }}</strong>
              <span class="hero-stat-label">{{ t('testing.statVerified') }}</span>
            </div>
          </aside>
        </div>
      </section>

      <section class="section">
        <div class="section-head">
          <div>
            <h2 class="section-title">{{ t('testing.featured') }}</h2>
            <p class="section-sub">{{ t('testing.featuredSub') }}</p>
          </div>
        </div>
        <div v-if="overview.featured.length" class="grid grid-12">
          <div v-for="tool in overview.featured.slice(0, 3)" :key="tool.slug" class="col-4">
            <ToolCard :tool="tool" />
          </div>
        </div>
        <DataState v-else state="empty" :title="t('testing.emptyTools')" />
      </section>

      <section class="section">
        <div class="section-head">
          <div>
            <h2 class="section-title">{{ t('testing.categories') }}</h2>
            <p class="section-sub">{{ t('testing.categoriesSub') }}</p>
          </div>
        </div>
        <div class="scene-grid">
          <RouterLink
            v-for="item in overview.categories"
            :key="item.key"
            class="scene-card panel"
            :to="{ path: '/testing/tools', query: { category: item.key } }"
          >
            <span class="scene-name">{{ item.name }}</span>
            <span class="scene-count">{{ item.count }}</span>
            <span v-if="item.description" class="scene-desc">{{ item.description }}</span>
          </RouterLink>
        </div>
      </section>

      <section class="section">
        <div class="section-head">
          <div>
            <h2 class="section-title">{{ t('testing.latestReviews') }}</h2>
          </div>
          <RouterLink class="panel-more" to="/testing/reviews">{{ t('testing.viewAll') }} →</RouterLink>
        </div>
        <div v-if="overview.latest_reviews.length" class="grid grid-12">
          <div v-for="review in overview.latest_reviews.slice(0, 3)" :key="review.slug" class="col-4">
            <ReviewCard :review="review" />
          </div>
        </div>
        <DataState v-else state="empty" :title="t('testing.emptyReviews')" />
      </section>

      <section class="section">
        <div class="section-head">
          <div>
            <h2 class="section-title">{{ t('testing.daily') }}</h2>
            <p class="section-sub">{{ t('testing.dailySub') }}</p>
          </div>
          <RouterLink class="panel-more" to="/daily">{{ t('testing.dailyLink') }} →</RouterLink>
        </div>
        <ol v-if="overview.daily_items.length" class="daily-list panel">
          <li v-for="item in overview.daily_items" :key="item.slug" class="daily-item">
            <RouterLink :to="`/intelligence/${item.slug}`" class="daily-link">
              <span class="daily-title">{{ item.title }}</span>
              <span v-if="item.why_it_matters" class="daily-why">{{ item.why_it_matters }}</span>
            </RouterLink>
          </li>
        </ol>
        <DataState v-else state="empty" :title="t('testing.dailyEmpty')" />
      </section>

      <section class="section">
        <div class="section-head">
          <div>
            <h2 class="section-title">{{ t('testing.toolsPreview') }}</h2>
          </div>
          <RouterLink class="panel-more" to="/testing/tools">{{ t('testing.viewAll') }} →</RouterLink>
        </div>
        <div v-if="preview.length" class="grid grid-12">
          <div v-for="tool in preview" :key="tool.slug" class="col-4">
            <ToolCard :tool="tool" />
          </div>
        </div>
        <DataState v-else state="empty" :title="t('testing.emptyTools')" />
      </section>

      <section class="subscribe-block panel">
        <div class="subscribe-copy">
          <h2 class="section-title">{{ t('testing.subscribeTitle') }}</h2>
          <p class="section-sub">{{ t('testing.subscribeSub') }}</p>
        </div>
        <SubscribeForm source="testing_hub" />
      </section>
    </template>

    <DataState v-else state="empty" :title="t('testing.emptyTools')" />
  </div>
</template>

<style scoped>
.testing-hero {
  /* Same surface as the home hero so the globe reads identically. */
  background: var(--bg-deep);
}

.testing-hero-title {
  margin: 12px 0 0;
  font-size: clamp(30px, 4vw, 52px);
  line-height: 1.02;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.hero-stat-date {
  font-size: 15px;
  line-height: 1.35;
}

.section {
  margin-top: 34px;
}

.section-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 14px;
}

.section-title {
  margin: 0;
  font-size: 18px;
  font-weight: 660;
  letter-spacing: -0.01em;
}

.section-sub {
  margin: 4px 0 0;
  color: var(--muted);
  font-size: 12.5px;
}

.scene-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 12px;
}

.scene-card {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 3px 8px;
  padding: 14px;
  color: inherit;
  transition: border-color 0.18s ease, transform 0.22s ease;
}

.scene-card:hover,
.scene-card:focus-visible {
  border-color: var(--border-strong);
  transform: translateY(-2px);
}

.scene-name {
  font-size: 13.5px;
  font-weight: 620;
}

.scene-count {
  font-family: var(--font-mono);
  color: var(--accent);
  font-size: 12px;
}

.scene-desc {
  grid-column: span 2;
  color: var(--muted-dim);
  font-size: 11px;
  line-height: 1.5;
}

.daily-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.daily-item + .daily-item {
  border-top: 1px solid var(--border);
}

.daily-link {
  display: grid;
  gap: 4px;
  padding: 13px 16px;
  color: inherit;
}

.daily-link:hover .daily-title {
  color: var(--accent);
}

.daily-title {
  font-size: 13.5px;
  font-weight: 560;
  transition: color 0.16s ease;
}

.daily-why {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.55;
}

.subscribe-block {
  display: grid;
  grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.1fr);
  gap: 24px;
  align-items: center;
  margin-top: 34px;
  padding: 22px 24px;
}

.subscribe-copy .section-sub {
  max-width: 380px;
}

@media (max-width: 900px) {
  .subscribe-block {
    grid-template-columns: 1fr;
  }
}
</style>
