<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRefreshOnVisible } from '@/composables/useRefreshOnVisible'
import { adminApi, ApiError } from '@/api/client'
import type { AdminDashboardData } from '@/types/api'
import BaseChart from '@/components/BaseChart.vue'
import DataState from '@/components/DataState.vue'
import { formatNumber } from '@/utils/format'
import { t } from '@/utils/i18n'

/**
 * One screen for "is the site being read, and is it up to date".
 *
 * The numbers are grouped by the question they answer: traffic (are people
 * arriving), engagement (are they doing anything), content (is there anything
 * to read), sources (is any feed quietly broken). Everything is counted from
 * the database on each request — this page is not cached, so a number here is
 * what the backend believes right now.
 */

const loading = ref(true)
const error = ref<string | null>(null)
const data = ref<AdminDashboardData | null>(null)
const range = ref<7 | 30 | 90>(30)

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await adminApi.dashboard(range.value)
    data.value = res.data
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('dash.loadFailed')
  } finally {
    loading.value = false
  }
}

function setRange(days: 7 | 30 | 90) {
  range.value = days
  load()
}

onMounted(load)
useRefreshOnVisible(load)

const traffic = computed(() => data.value?.traffic ?? null)
const engagement = computed(() => data.value?.engagement ?? null)
const content = computed(() => data.value?.content ?? null)
const collection = computed(() => data.value?.collection ?? null)

// Period over period, not day over day: comparing a 30-day window to a single
// day always reads as a collapse.
const periodChange = computed(() => {
  const tr = traffic.value
  if (!tr || tr.prev_visitors === 0) return null
  return Math.round(((tr.prev_visitors === 0 ? 0 : (rangeTotal.value - tr.prev_visitors) / tr.prev_visitors) * 100))
})

const rangeTotal = computed(() => {
  const tr = traffic.value
  if (!tr) return 0
  return tr.days.reduce((sum, d) => sum + d.visitors, 0)
})

const todayChange = computed(() => {
  const tr = traffic.value
  if (!tr || tr.yesterday_visitors === 0) return null
  return Math.round(((tr.today_visitors - tr.yesterday_visitors) / tr.yesterday_visitors) * 100)
})

const humanShare = computed(() => {
  const tr = traffic.value
  if (!tr || tr.today_visitors === 0) return null
  return Math.round((tr.today_human / tr.today_visitors) * 100)
})

function shortDate(iso: string): string {
  const [, m, d] = iso.split('-')
  return `${Number(m)}/${Number(d)}`
}

function clockOf(iso: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return Number.isNaN(d.getTime())
    ? '—'
    : d.toLocaleString(undefined, { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

// Two series on one axis: views are always >= visitors, so a shared scale is
// honest here and avoids a second axis nobody reads.
const trendOption = computed(() => {
  const days = traffic.value?.days ?? []
  return {
    grid: { left: 8, right: 16, top: 28, bottom: 24, containLabel: true },
    tooltip: { trigger: 'axis' },
    legend: { data: [t('dash.seriesViews'), t('dash.seriesVisitors')], right: 8, top: 0, textStyle: { fontSize: 11 } },
    xAxis: {
      type: 'category',
      data: days.map((d) => shortDate(d.view_date)),
      axisLine: { lineStyle: { color: 'rgba(148,163,184,0.25)' } },
      axisLabel: { fontSize: 10, interval: days.length > 45 ? 4 : 0 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: 'rgba(148,163,184,0.12)' } },
      axisLabel: { fontSize: 10 },
    },
    series: [
      {
        name: t('dash.seriesViews'),
        type: 'line',
        smooth: true,
        showSymbol: false,
        data: days.map((d) => d.views),
        areaStyle: { opacity: 0.12 },
        lineStyle: { width: 2 },
      },
      {
        name: t('dash.seriesVisitors'),
        type: 'line',
        smooth: true,
        showSymbol: false,
        data: days.map((d) => d.visitors),
        lineStyle: { width: 1.6, type: 'dashed' },
      },
    ],
  }
})

const hours = computed(() => {
  const rows = traffic.value?.hours ?? []
  const max = Math.max(1, ...rows.map((r) => r.views))
  return rows.map((r) => ({ ...r, pct: Math.max(2, Math.round((r.views / max) * 100)) }))
})

const sources = computed(() => data.value?.sources ?? [])

function sourceState(row: { enabled: boolean; status: string; failed_runs_in_range: number }) {
  if (!row.enabled) return 'off'
  if (row.status === 'degraded' || row.failed_runs_in_range > 0) return 'warn'
  return 'ok'
}
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1 class="page-title">{{ t('dash.title') }}</h1>
        <p class="page-sub">{{ t('dash.subtitle') }}</p>
      </div>
      <div class="tabs">
        <button
          v-for="d in ([7, 30, 90] as const)"
          :key="d"
          class="tab"
          :class="{ active: range === d }"
          type="button"
          @click="setRange(d)"
        >
          {{ d }} {{ t('dash.days') }}
        </button>
      </div>
    </div>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <template v-else-if="data && traffic && engagement && content">
      <!-- Traffic: the question is "are people arriving, and how many are people". -->
      <section class="grid grid-12 flow" style="margin-top: var(--gap)">
        <div class="col-3">
          <div class="panel dash-card">
            <div class="dash-label">{{ t('dash.todayVisitors') }}</div>
            <div class="dash-value">{{ formatNumber(traffic.today_visitors) }}</div>
            <div class="dash-note">
              <span>{{ t('dash.viewsLabel') }} {{ formatNumber(traffic.today_views) }}</span>
              <span v-if="todayChange !== null" :class="todayChange >= 0 ? 'up' : 'down'">
                {{ todayChange >= 0 ? '+' : '' }}{{ todayChange }}% {{ t('dash.vsYesterday') }}
              </span>
            </div>
          </div>
        </div>
        <div class="col-3">
          <div class="panel dash-card">
            <div class="dash-label">{{ t('dash.humanVisitors') }}</div>
            <div class="dash-value">{{ formatNumber(traffic.today_human) }}</div>
            <div class="dash-note">
              <span v-if="humanShare !== null">{{ humanShare }}% {{ t('dash.ofToday') }}</span>
              <span>{{ formatNumber(traffic.today_bot) }} {{ t('dash.bots') }}</span>
            </div>
          </div>
        </div>
        <div class="col-3">
          <div class="panel dash-card">
            <div class="dash-label">{{ t('dash.last7') }}</div>
            <div class="dash-value">{{ formatNumber(traffic.last7_visitors) }}</div>
            <div class="dash-note"><span>{{ t('dash.viewsLabel') }} {{ formatNumber(traffic.last7_views) }}</span></div>
          </div>
        </div>
        <div class="col-3">
          <div class="panel dash-card">
            <div class="dash-label">{{ t('dash.periodVisitors').replace('{n}', String(range)) }}</div>
            <div class="dash-value">{{ formatNumber(rangeTotal) }}</div>
            <div class="dash-note">
              <span v-if="periodChange !== null" :class="periodChange >= 0 ? 'up' : 'down'">
                {{ periodChange >= 0 ? '+' : '' }}{{ periodChange }}% {{ t('dash.vsPrevPeriod') }}
              </span>
              <span v-else>{{ t('dash.noBaseline') }}</span>
            </div>
          </div>
        </div>
      </section>

      <section class="panel" style="margin-top: var(--gap)">
        <div class="panel-head">
          <h2 class="panel-title">{{ t('dash.trendTitle') }}</h2>
          <span class="panel-more">{{ t('dash.peak') }} {{ formatNumber(Math.max(0, ...traffic.days.map((d) => d.views))) }}</span>
        </div>
        <div class="panel-body">
          <BaseChart v-if="traffic.days.length" :option="trendOption" height="260px" :label="t('dash.trendLabel')" />
          <p v-else class="state" style="padding: 24px">{{ t('dash.empty') }}</p>
        </div>
      </section>

      <section class="grid grid-12 flow" style="margin-top: var(--gap)">
        <div class="col-7">
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('dash.topPages') }}</h2>
              <span class="panel-more">{{ t('dash.sortedByViews') }}</span>
            </div>
            <div class="table-wrap">
              <table class="table">
                <thead>
                  <tr>
                    <th>{{ t('dash.colPath') }}</th>
                    <th class="num">{{ t('dash.colVisitors') }}</th>
                    <th class="num">{{ t('dash.colViews') }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="row in traffic.top_paths" :key="row.path">
                    <td class="dash-path">{{ row.path }}</td>
                    <td class="num">{{ formatNumber(row.visitors) }}</td>
                    <td class="num">{{ formatNumber(row.views) }}</td>
                  </tr>
                  <tr v-if="!traffic.top_paths.length">
                    <td colspan="3" class="state" style="padding: 24px">{{ t('dash.empty') }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div class="col-5">
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('dash.hoursTitle') }}</h2>
              <span class="panel-more">{{ t('dash.todayOnly') }}</span>
            </div>
            <div class="panel-body">
              <div v-if="hours.length" class="hour-chart">
                <div v-for="h in hours" :key="h.hour" class="hour-col" :title="`${h.hour}:00 · ${h.views}`">
                  <div class="hour-bar" :style="{ height: `${h.pct}%` }"></div>
                  <span class="hour-label">{{ h.hour }}</span>
                </div>
              </div>
              <p v-else class="state" style="padding: 24px">{{ t('dash.todayNoData') }}</p>
            </div>
          </div>
        </div>
      </section>

      <!-- Engagement and content: what people do, and what there is to read. -->
      <section class="grid grid-12 flow" style="margin-top: var(--gap)">
        <div class="col-4">
          <div class="panel">
            <div class="panel-head"><h2 class="panel-title">{{ t('dash.engagementTitle') }}</h2></div>
            <div class="panel-body dash-list">
              <div class="dash-row">
                <span>{{ t('dash.likes') }}</span>
                <span class="dash-row-value">
                  {{ formatNumber(engagement.likes_total) }}
                  <em>{{ t('dash.todayLabel') }} {{ engagement.likes_today }}</em>
                </span>
              </div>
              <div class="dash-row">
                <span>{{ t('dash.submissions') }}</span>
                <span class="dash-row-value">
                  {{ formatNumber(engagement.submissions_total) }}
                  <em>{{ t('dash.last7Label') }} {{ engagement.submissions_7d }}</em>
                </span>
              </div>
              <div class="dash-row">
                <span>{{ t('dash.submissionsPending') }}</span>
                <span class="dash-row-value" :class="{ warn: engagement.submissions_pending > 0 }">
                  {{ formatNumber(engagement.submissions_pending) }}
                </span>
              </div>
              <div class="dash-row">
                <span>{{ t('dash.feedback') }}</span>
                <span class="dash-row-value">
                  {{ formatNumber(engagement.feedback_total) }}
                  <em>{{ t('dash.last7Label') }} {{ engagement.feedback_7d }}</em>
                </span>
              </div>
              <div class="dash-row">
                <span>{{ t('dash.feedbackPending') }}</span>
                <span class="dash-row-value" :class="{ warn: engagement.feedback_pending > 0 }">
                  {{ formatNumber(engagement.feedback_pending) }}
                </span>
              </div>
            </div>
          </div>
        </div>

        <div class="col-4">
          <div class="panel">
            <div class="panel-head"><h2 class="panel-title">{{ t('dash.contentTitle') }}</h2></div>
            <div class="panel-body dash-list">
              <div class="dash-row">
                <span>{{ t('dash.projects') }}</span>
                <span class="dash-row-value">{{ formatNumber(content.projects) }}</span>
              </div>
              <div class="dash-row">
                <span>{{ t('dash.agentsModels') }}</span>
                <span class="dash-row-value">{{ formatNumber(content.agents) }} · {{ formatNumber(content.models) }}</span>
              </div>
              <div class="dash-row">
                <span>{{ t('dash.publishedItems') }}</span>
                <span class="dash-row-value">
                  {{ formatNumber(content.published_items) }}
                  <em>{{ t('dash.todayLabel') }} {{ content.published_today }}</em>
                </span>
              </div>
              <div class="dash-row">
                <span>{{ t('dash.pendingReview') }}</span>
                <span class="dash-row-value" :class="{ warn: content.pending_review > 0 }">
                  {{ formatNumber(content.pending_review) }}
                </span>
              </div>
              <div class="dash-row">
                <span>{{ t('dash.reportToday') }}</span>
                <span class="dash-row-value">
                  <template v-if="content.report_today_status">
                    {{ formatNumber(content.report_today_items ?? 0) }}
                    <em>{{ content.report_today_status }}</em>
                  </template>
                  <em v-else>{{ t('dash.reportMissing') }}</em>
                </span>
              </div>
            </div>
          </div>
        </div>

        <div class="col-4">
          <div class="panel">
            <div class="panel-head"><h2 class="panel-title">{{ t('dash.collectionTitle') }}</h2></div>
            <div class="panel-body dash-list">
              <div class="dash-row">
                <span>{{ t('dash.runs24h') }}</span>
                <span class="dash-row-value">{{ formatNumber(collection?.runs_24h ?? 0) }}</span>
              </div>
              <div class="dash-row">
                <span>{{ t('dash.failed24h') }}</span>
                <span class="dash-row-value" :class="{ warn: (collection?.failed_24h ?? 0) > 0 }">
                  {{ formatNumber(collection?.failed_24h ?? 0) }}
                </span>
              </div>
              <div class="dash-row">
                <span>{{ t('dash.created24h') }}</span>
                <span class="dash-row-value">{{ formatNumber(collection?.created_24h ?? 0) }}</span>
              </div>
              <div class="dash-row">
                <span>{{ t('dash.lastRun') }}</span>
                <span class="dash-row-value"><em>{{ clockOf(collection?.last_run_at ?? null) }}</em></span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section class="panel" style="margin-top: var(--gap)">
        <div class="panel-head">
          <h2 class="panel-title">{{ t('dash.sourcesTitle') }}</h2>
          <span class="panel-more">{{ t('dash.sourcesHint') }}</span>
        </div>
        <div class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th>{{ t('dash.colSource') }}</th>
                <th>{{ t('dash.colState') }}</th>
                <th>{{ t('dash.colLastSuccess') }}</th>
                <th class="num">{{ t('dash.colRuns') }}</th>
                <th class="num">{{ t('dash.colFailed') }}</th>
                <th class="num">{{ t('dash.colItems') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in sources" :key="row.key">
                <td>{{ row.name }}</td>
                <td>
                  <span class="dash-dot" :class="sourceState(row)"></span>
                  <span class="dash-state-text">{{ row.enabled ? row.status : t('dash.off') }}</span>
                </td>
                <td class="dash-mono">{{ clockOf(row.last_success_at) }}</td>
                <td class="num">{{ formatNumber(row.runs_in_range) }}</td>
                <td class="num" :class="{ down: row.failed_runs_in_range > 0 }">{{ formatNumber(row.failed_runs_in_range) }}</td>
                <td class="num">{{ formatNumber(row.items_in_range) }}</td>
              </tr>
              <tr v-if="!sources.length">
                <td colspan="6" class="state" style="padding: 24px">{{ t('dash.empty') }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <p class="dash-foot">{{ t('dash.generatedAt') }} {{ clockOf(data.generated_at) }}</p>
    </template>
  </div>
</template>

<style scoped>
.flow {
  align-items: stretch;
}

.dash-card {
  padding: 18px;
  display: grid;
  gap: 6px;
  height: 100%;
}

.dash-label {
  font-size: 12px;
  color: var(--muted-dim);
}

.dash-value {
  font-family: var(--font-mono);
  font-size: 30px;
  font-weight: 600;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.dash-note {
  font-size: 11.5px;
  color: var(--muted-dim);
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.dash-note .up {
  color: var(--success);
}

.dash-note .down {
  color: var(--error);
}

.dash-path {
  font-family: var(--font-mono);
  font-size: 12px;
  word-break: break-all;
}

/* Hour-of-day bars: same visual language as the traffic chart, height only. */
.hour-chart {
  display: flex;
  align-items: flex-end;
  gap: 4px;
  height: 150px;
  padding-top: 10px;
}

.hour-col {
  flex: 1;
  min-width: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  align-items: center;
  gap: 4px;
}

.hour-bar {
  width: 100%;
  border-radius: 3px 3px 0 0;
  background: linear-gradient(180deg, var(--cyan), color-mix(in srgb, var(--cyan) 35%, transparent));
  min-height: 2px;
}

.hour-label {
  font-size: 9px;
  color: var(--muted-dim);
  font-variant-numeric: tabular-nums;
}

.dash-list {
  display: grid;
  gap: 10px;
}

.dash-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  font-size: 12.5px;
  color: var(--muted);
}

.dash-row-value {
  font-family: var(--font-mono);
  color: var(--fg);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.dash-row-value em {
  font-style: normal;
  font-size: 10.5px;
  color: var(--muted-dim);
  margin-left: 6px;
}

.dash-row-value.warn {
  color: var(--warning);
}

.dash-dot {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  margin-right: 6px;
  vertical-align: 1px;
}

.dash-dot.ok {
  background: var(--success);
}

.dash-dot.warn {
  background: var(--warning);
}

.dash-dot.off {
  background: var(--muted-dim);
}

.dash-state-text {
  font-size: 12px;
  color: var(--muted);
}

.dash-mono {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--muted);
}

.down {
  color: var(--error);
}

.dash-foot {
  margin: 14px 0 0;
  font-size: 11px;
  color: var(--muted-dim);
  text-align: right;
}

@media (max-width: 900px) {
  .dash-value {
    font-size: 24px;
  }
}
</style>
