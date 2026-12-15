<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRefreshOnVisible } from '@/composables/useRefreshOnVisible'
import { RouterLink } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { DailyReportData, DailySummary, IntelligenceCardData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import SourceAvatar from '@/components/SourceAvatar.vue'
import { categoryName, formatDate, formatNumber, relativeTime } from '@/utils/format'
import { t } from '@/utils/i18n'
import { reportHeading, reportIntro, sectionTitle } from '@/utils/labels'

const loading = ref(true)
const error = ref<string | null>(null)
const reports = ref<DailySummary[]>([])
const report = ref<DailyReportData | null>(null)

function itemLink(item: IntelligenceCardData): string {
  return item.entity_slug ? `/projects/${item.entity_slug}` : `/intelligence/${item.slug}`
}

function stat(key: string): number {
  const value = report.value?.stats[key]
  return typeof value === 'number' ? value : 0
}

// A stat card doubles as a filter: the count is the affordance, and clicking it
// narrows the list to that section. `null` means "everything".
const activeSection = ref<string | null>(null)

// Each card names the section it filters to; a card with no matching section
// still shows its count but the click is a no-op, which is honest.
const FILTER_CARDS = [
  { key: 'project', stat: 'projects', label: 'daily.statProjects', window: 'daily.statProjectsWindow' },
  { key: 'discussion', stat: 'discussions', label: 'daily.statDiscussions', window: 'daily.statDiscussionsWindow' },
  { key: 'paper', stat: 'papers', label: 'daily.statPapers', window: 'daily.statPapersWindow' },
  { key: 'ai_news', stat: 'news', label: 'daily.statNews', window: 'daily.statNewsWindow' },
] as const

const visibleSections = computed(() => {
  const all = report.value?.sections ?? []
  if (!activeSection.value) return all
  return all.filter((section) => section.section_key === activeSection.value)
})

function toggleSection(key: string) {
  activeSection.value = activeSection.value === key ? null : key
}

async function load() {
  loading.value = true
  error.value = null
  const [listResult, latestResult] = await Promise.allSettled([api.dailyList(), api.dailyLatest()])

  if (listResult.status === 'rejected') {
    error.value = listResult.reason instanceof ApiError ? listResult.reason.message : t('daily.emptyListTitle')
    loading.value = false
    return
  }
  reports.value = listResult.value.data

  if (latestResult.status === 'fulfilled') {
    report.value = latestResult.value.data
  } else if (latestResult.reason instanceof ApiError && latestResult.reason.status === 404) {
    report.value = null
  } else {
    error.value = latestResult.reason instanceof ApiError ? latestResult.reason.message : t('state.error.title')
    loading.value = false
    return
  }
  loading.value = false
}

onMounted(load)
useRefreshOnVisible(load)
</script>

<template>
  <div class="page">
    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />

    <template v-else>
      <header class="page-head">
        <div>
          <h1 class="page-title">{{ t('daily.title') }}</h1>
          <p class="page-sub">{{ t('daily.subtitle') }}</p>
        </div>
        <RouterLink v-if="report" class="btn btn-ghost btn-sm" :to="`/daily/${report.report_date}`">
          {{ t('daily.permalink') }}
        </RouterLink>
      </header>

      <div class="grid grid-12">
        <aside class="col-4">
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('daily.publishedList') }}</h2>
              <span class="panel-more">{{ reports.length }} {{ t('daily.issuesUnit') }}</span>
            </div>
            <DataState
              v-if="!reports.length"
              state="empty"
              :title="t('daily.emptyListTitle')"
              :message="t('daily.emptyListMessage')"
            />
            <nav v-else :aria-label="t('daily.listLabel')">
              <RouterLink
                v-for="entry in reports"
                :key="entry.report_date"
                :to="`/daily/${entry.report_date}`"
                class="rank-row"
                style="grid-template-columns: minmax(0, 1fr) auto"
              >
                <span class="rank-main">
                  <span class="rank-name" style="display: block">{{ formatDate(entry.report_date) }}</span>
                  <span class="rank-desc" style="display: block">{{ reportHeading(entry.report_date, entry.title) }}</span>
                </span>
                <span class="chip success">{{ t('daily.statusPublished') }}</span>
              </RouterLink>
            </nav>
          </div>
        </aside>

        <main class="col-8">
          <DataState
            v-if="!report"
            state="empty"
            :title="t('daily.emptyListTitle')"
            :message="t('daily.emptyListMessage')"
          />

          <template v-else>
            <div class="panel">
              <div class="panel-head">
                <h2 class="panel-title">{{ reportHeading(report.report_date, report.title) }}</h2>
                <span class="panel-more">
                  {{ formatDate(report.report_date) }} · {{ relativeTime(report.published_at) }}
                </span>
              </div>
              <div class="panel-body">
                <p v-if="report.intro" class="prose" style="margin: 0 0 12px">{{ reportIntro(report.report_date, report.stats.partial, report.intro) }}</p>
                <div class="detail-meta">
                  <span class="chip success">{{ t('daily.statusPublished') }}</span>
                  <span v-if="report.stats.partial === true" class="chip warning">{{ t('daily.statusInProgress') }}</span>
                  <span class="chip">{{ report.timezone }}</span>
                  <span class="chip">{{ t('daily.generatedAt') }} {{ formatDate(report.generated_at, true) }}</span>
                </div>
              </div>
            </div>

            <section class="metric-strip" :aria-label="t('daily.dailyStats')">
              <button
                type="button"
                class="metric metric-filter"
                :class="{ active: activeSection === null }"
                :aria-pressed="activeSection === null"
                @click="activeSection = null"
              >
                <div style="min-width: 0">
                  <div class="metric-value">{{ formatNumber(stat('items')) }}</div>
                  <div class="metric-label">{{ t('daily.statItems') }}</div>
                  <div class="metric-window">{{ t('daily.statItemsWindow') }}</div>
                </div>
              </button>
              <button
                v-for="entry in FILTER_CARDS"
                :key="entry.key"
                type="button"
                class="metric metric-filter"
                :class="{ active: activeSection === entry.key }"
                :aria-pressed="activeSection === entry.key"
                @click="toggleSection(entry.key)"
              >
                <div style="min-width: 0">
                  <div class="metric-value">{{ formatNumber(stat(entry.stat)) }}</div>
                  <div class="metric-label">{{ t(entry.label) }}</div>
                  <div class="metric-window">{{ t(entry.window) }}</div>
                </div>
              </button>
              <article class="metric">
                <div style="min-width: 0">
                  <div class="metric-value">{{ report.stats.partial === true ? t('daily.statusRunning') : t('daily.statusComplete') }}</div>
                  <div class="metric-label">{{ t('daily.statStatus') }}</div>
                  <div class="metric-window">{{ report.timezone }}</div>
                </div>
              </article>
            </section>

            <p class="chart-note" style="padding: 10px 0 0">
              {{ t('daily.windowPre') }}
              <span style="color: var(--fg)">{{ report.timezone }} 00:00–24:00</span>
              {{ t('daily.windowPost') }}
            </p>

            <DataState
              v-if="!report.sections.length"
              state="empty"
              :title="t('daily.emptySectionsTitle')"
              :message="t('daily.emptySectionsMessage')"
            />

            <section
              v-for="section in visibleSections"
              :key="section.section_key"
              class="panel"
              style="margin-top: var(--gap)"
            >
              <div class="panel-head">
                <h2 class="panel-title">{{ sectionTitle(section.section_key, section.title) }}</h2>
                <span class="panel-more">{{ section.items.length }} {{ t('common.items') }}</span>
              </div>
              <div class="panel-body">
                <div class="card-grid">
                  <RouterLink
                    v-for="item in section.items"
                    :key="item.slug"
                    :to="itemLink(item)"
                    class="project-card"
                  >
                    <div class="project-card-head">
                      <SourceAvatar :src="item.avatar_url" :name="item.title" :size="20" />
                      <span class="chip accent">{{ categoryName(item.category) }}</span>
                      <span v-if="item.ai_generated" class="chip warning" style="margin-left: auto">{{ t('daily.aiGenerated') }}</span>
                    </div>
                    <div class="project-card-title">{{ item.title }}</div>
                    <p v-if="item.summary" class="project-card-desc">{{ item.summary }}</p>
                    <div class="project-card-foot">
                      <span>{{ relativeTime(item.published_at || item.source_published_at || item.collected_at) }}</span>
                    </div>
                  </RouterLink>
                </div>
              </div>
            </section>
          </template>
        </main>
      </div>
    </template>
  </div>
</template>
