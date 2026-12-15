<script setup lang="ts">
/**
 * SEO health for the /testing channel.
 *
 * Read-only counters: which published pages lack the fields search needs, and
 * how many sitemap URLs each content type contributes. The fix is always an
 * edit on the tools or reviews screen, linked from here.
 */
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { adminApi, ApiError } from '@/api/client'
import type { SeoHealthData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatNumber } from '@/utils/format'
import { t } from '@/utils/i18n'

const data = ref<SeoHealthData | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)

const sitemapTotal = computed(() => {
  const value = data.value
  if (!value) return 0
  return value.sitemap_urls.total ?? Object.values(value.sitemap_urls).reduce((sum, count) => sum + count, 0)
})

const sitemapRows = computed(() => {
  const value = data.value
  if (!value) return []
  return Object.entries(value.sitemap_urls).map(([key, count]) => ({ key, count }))
})

const toolProblems = computed(() => {
  const value = data.value
  if (!value) return []
  return [
    { key: 'missingTitle', value: value.tools_missing_seo_title },
    { key: 'missingDescription', value: value.tools_missing_seo_description },
    { key: 'missingBody', value: value.tools_missing_description },
    { key: 'neverVerified', value: value.tools_never_verified },
  ]
})

const reviewProblems = computed(() => {
  const value = data.value
  if (!value) return []
  return [
    { key: 'missingTitle', value: value.reviews_missing_seo_title },
    { key: 'missingDescription', value: value.reviews_missing_seo_description },
    { key: 'missingBody', value: value.reviews_missing_body },
  ]
})

function sitemapLabel(key: string): string {
  if (key === 'tools') return t('aseo.toolsSection')
  if (key === 'reviews') return t('aseo.reviewsSection')
  if (key === 'total') return t('aseo.sitemapTotal')
  return key
}

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await adminApi.seoHealth()
    data.value = res.data
  } catch (err) {
    data.value = null
    error.value = err instanceof ApiError ? err.message : t('aseo.loadFailed')
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('aseo.title') }}</h1>
        <p class="page-sub">{{ t('aseo.subtitle') }}</p>
      </div>
    </header>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <template v-else-if="data">
      <div class="stat-grid">
        <div class="panel stat-card">
          <span class="stat-label">{{ t('aseo.toolsPublished') }}</span>
          <strong class="stat-value">{{ formatNumber(data.tools_published) }}</strong>
          <RouterLink to="/admin/testing/tools" class="stat-link">{{ t('aseo.fixTools') }}</RouterLink>
        </div>
        <div class="panel stat-card">
          <span class="stat-label">{{ t('aseo.reviewsPublished') }}</span>
          <strong class="stat-value">{{ formatNumber(data.reviews_published) }}</strong>
          <RouterLink to="/admin/testing/reviews" class="stat-link">{{ t('aseo.fixReviews') }}</RouterLink>
        </div>
        <div class="panel stat-card">
          <span class="stat-label">{{ t('aseo.sitemapTotal') }}</span>
          <strong class="stat-value">{{ formatNumber(sitemapTotal) }}</strong>
        </div>
      </div>

      <div class="grid grid-12">
        <section class="panel col-6">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('aseo.toolsSection') }}</h2>
            <RouterLink to="/admin/testing/tools" class="panel-more">{{ t('aseo.fixTools') }}</RouterLink>
          </div>
          <div class="panel-body">
            <dl class="problem-list">
              <template v-for="problem in toolProblems" :key="problem.key">
                <dt>{{ t(`aseo.${problem.key}`) }}</dt>
                <dd :class="{ warn: problem.value > 0 }">{{ formatNumber(problem.value) }}</dd>
              </template>
            </dl>
          </div>
        </section>

        <section class="panel col-6">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('aseo.reviewsSection') }}</h2>
            <RouterLink to="/admin/testing/reviews" class="panel-more">{{ t('aseo.fixReviews') }}</RouterLink>
          </div>
          <div class="panel-body">
            <dl class="problem-list">
              <template v-for="problem in reviewProblems" :key="problem.key">
                <dt>{{ t(`aseo.${problem.key}`) }}</dt>
                <dd :class="{ warn: problem.value > 0 }">{{ formatNumber(problem.value) }}</dd>
              </template>
            </dl>
          </div>
        </section>
      </div>

      <section class="panel sitemap-panel">
        <div class="panel-head">
          <h2 class="panel-title">{{ t('aseo.sitemap') }}</h2>
        </div>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th>{{ t('aseo.kind') }}</th>
                <th class="num">{{ t('aseo.count') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in sitemapRows" :key="row.key">
                <td>{{ sitemapLabel(row.key) }}</td>
                <td class="num">{{ formatNumber(row.count) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <p class="note">{{ t('aseo.note') }}</p>
    </template>
  </div>
</template>

<style scoped>
.stat-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 10px;
  margin-bottom: var(--gap);
}

.stat-card {
  display: grid;
  gap: 6px;
  padding: 14px 16px;
  align-content: start;
}

.stat-label {
  color: var(--muted);
  font-size: 11.5px;
}

.stat-value {
  font-family: var(--font-mono);
  font-size: 22px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.stat-link {
  color: var(--cyan);
  font-size: 11.5px;
}

.problem-list {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 8px 12px;
  margin: 0;
  font-size: 12.5px;
}

.problem-list dt {
  color: var(--muted);
}

.problem-list dd {
  margin: 0;
  font-family: var(--font-mono);
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.problem-list dd.warn {
  color: var(--warning);
}

.sitemap-panel {
  margin-top: var(--gap);
}

.table {
  min-width: 420px;
}

.note {
  margin-top: var(--gap);
  color: var(--muted);
  font-size: 12px;
  line-height: 1.7;
}

@media (max-width: 900px) {
  .col-6 {
    grid-column: span 12;
  }
}
</style>
