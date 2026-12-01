<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { DailyReportData, DailySummary, IntelligenceCardData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { categoryName, formatDate, formatNumber, relativeTime } from '@/utils/format'
import { t } from '@/utils/i18n'
import { reportHeading, reportIntro, sectionTitle } from '@/utils/labels'

const route = useRoute()
const loading = ref(true)
const error = ref<string | null>(null)
const notFound = ref(false)
const report = ref<DailyReportData | null>(null)
const reports = ref<DailySummary[]>([])

const date = computed(() => String(route.params.date ?? ''))

const itemTypeLabels: Record<string, string> = {
  project: 'intelType.project',
  discussion: 'intelType.discussion',
  paper: 'intelType.paper',
  model: 'intelType.model',
  agent: 'intelType.agent',
  tool: 'intelType.tool',
  release: 'intelType.release',
}

function itemTypeLabel(type: string): string {
  return itemTypeLabels[type] ? t(itemTypeLabels[type]) : type
}

const listIndex = computed(() => reports.value.findIndex((entry) => entry.report_date === date.value))
const newer = computed(() => (listIndex.value > 0 ? reports.value[listIndex.value - 1] : null))
const older = computed(() =>
  listIndex.value >= 0 && listIndex.value < reports.value.length - 1 ? reports.value[listIndex.value + 1] : null,
)

function itemLink(item: IntelligenceCardData): string {
  return item.entity_slug ? `/projects/${item.entity_slug}` : `/intelligence/${item.slug}`
}

function stat(key: string): number {
  const value = report.value?.stats[key]
  return typeof value === 'number' ? value : 0
}

async function load() {
  loading.value = true
  error.value = null
  notFound.value = false
  report.value = null

  const [listResult, reportResult] = await Promise.allSettled([api.dailyList(), api.daily(date.value)])

  if (listResult.status === 'fulfilled') {
    reports.value = listResult.value.data
  }

  if (reportResult.status === 'fulfilled') {
    report.value = reportResult.value.data
  } else if (reportResult.reason instanceof ApiError && reportResult.reason.status === 404) {
    notFound.value = true
  } else {
    error.value = reportResult.reason instanceof ApiError ? reportResult.reason.message : t('daily.title')
  }
  loading.value = false
}

watch(() => route.params.date, load, { immediate: true })
</script>

<template>
  <div class="page">
    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />

    <template v-else>
      <header class="page-head">
        <div>
          <p class="page-sub">{{ formatDate(report?.report_date ?? date) }}</p>
          <h1 class="page-title">{{ report ? reportHeading(report.report_date, report.title) : t('daily.title') }}</h1>
        </div>
        <div style="display: flex; flex-wrap: wrap; gap: 8px">
          <RouterLink v-if="newer" class="btn btn-ghost btn-sm" :to="`/daily/${newer.report_date}`">
            {{ t('dailyDetail.newer') }}
          </RouterLink>
          <RouterLink v-if="older" class="btn btn-ghost btn-sm" :to="`/daily/${older.report_date}`">
            {{ t('dailyDetail.older') }}
          </RouterLink>
          <RouterLink class="btn btn-ghost btn-sm" to="/daily">{{ t('dailyDetail.back') }}</RouterLink>
        </div>
      </header>

      <DataState
        v-if="notFound || !report"
        state="empty"
        :title="t('dailyDetail.notFoundTitle')"
        :message="t('dailyDetail.notFoundPrefix') + date + t('dailyDetail.notFoundSuffix')"
      />

      <template v-else>
        <div class="panel">
          <div class="panel-body">
            <p v-if="report.intro" class="prose" style="margin: 0 0 12px">{{ reportIntro(report.report_date, report.stats.partial, report.intro) }}</p>
            <div class="detail-meta">
              <span class="chip success">{{ t('daily.statusPublished') }}</span>
              <span v-if="report.stats.partial === true" class="chip warning">{{ t('daily.statusInProgress') }}</span>
              <span class="chip">{{ report.timezone }}</span>
              <span class="chip">{{ t('dailyDetail.publishedAt') }} {{ formatDate(report.published_at, true) }}</span>
              <span class="chip">{{ t('dailyDetail.generatedAt') }} {{ formatDate(report.generated_at, true) }}</span>
            </div>
          </div>
        </div>

        <section class="metric-strip" :aria-label="t('daily.dailyStats')">
          <article class="metric">
            <div style="min-width: 0">
              <div class="metric-value">{{ formatNumber(stat('items')) }}</div>
              <div class="metric-label">{{ t('daily.statItems') }}</div>
              <div class="metric-window">{{ t('daily.statItemsWindow') }}</div>
            </div>
          </article>
          <article class="metric">
            <div style="min-width: 0">
              <div class="metric-value">{{ formatNumber(stat('projects')) }}</div>
              <div class="metric-label">{{ t('daily.statProjects') }}</div>
              <div class="metric-window">{{ t('daily.statProjectsWindow') }}</div>
            </div>
          </article>
          <article class="metric">
            <div style="min-width: 0">
              <div class="metric-value">{{ formatNumber(stat('discussions')) }}</div>
              <div class="metric-label">{{ t('daily.statDiscussions') }}</div>
              <div class="metric-window">{{ t('daily.statDiscussionsWindow') }}</div>
            </div>
          </article>
          <article class="metric">
            <div style="min-width: 0">
              <div class="metric-value">{{ formatNumber(stat('papers')) }}</div>
              <div class="metric-label">{{ t('daily.statPapers') }}</div>
              <div class="metric-window">{{ t('daily.statPapersWindow') }}</div>
            </div>
          </article>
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
          v-for="section in report.sections"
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
                  <!-- Discussions/papers carry a coarse classifier category; the type chip is the honest label. -->
                  <span v-if="item.item_type !== 'discussion' && item.item_type !== 'paper'" class="chip accent">{{ categoryName(item.category) }}</span>
                  <span class="chip">{{ itemTypeLabel(item.item_type) }}</span>
                  <span v-if="item.ai_generated" class="chip warning" style="margin-left: auto">{{ t('daily.aiGenerated') }}</span>
                </div>
                <div class="project-card-title">{{ item.title }}</div>
                <p class="project-card-desc">{{ item.summary }}</p>
                <div class="project-card-foot">
                  <span>{{ relativeTime(item.published_at || item.source_published_at || item.collected_at) }}</span>
                  <span v-if="item.entity_slug" style="margin-left: auto">{{ t('dailyDetail.relatedProject') }}</span>
                </div>
              </RouterLink>
            </div>
          </div>
        </section>
      </template>
    </template>
  </div>
</template>
