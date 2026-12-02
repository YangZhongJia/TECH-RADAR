<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRefreshOnVisible } from '@/composables/useRefreshOnVisible'
import { adminApi, ApiError } from '@/api/client'
import type { AdminAnalyticsData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatNumber } from '@/utils/format'
import { t } from '@/utils/i18n'

const loading = ref(true)
const error = ref<string | null>(null)
const data = ref<AdminAnalyticsData | null>(null)
const range = ref<7 | 30 | 90>(30)

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await adminApi.analytics(range.value)
    data.value = res.data
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('analytics.loadFailed')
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

// A bar chart drawn with divs: the values are small integers, and a chart
// library would add 500 kB for one sparkline.
const maxVisitors = computed(() => Math.max(1, ...(data.value?.days ?? []).map((d) => d.visitors)))
const bars = computed(() =>
  (data.value?.days ?? []).map((d) => ({
    ...d,
    pct: Math.max(2, Math.round((d.visitors / maxVisitors.value) * 100)),
  })),
)

const change = computed(() => {
  const d = data.value
  if (!d || d.yesterday_visitors === 0) return null
  return Math.round(((d.today_visitors - d.yesterday_visitors) / d.yesterday_visitors) * 100)
})

function clockOf(iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? '—' : d.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
}

function shortDate(iso: string): string {
  const [, m, day] = iso.split('-')
  return `${Number(m)}/${Number(day)}`
}
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1 class="page-title">{{ t('analytics.title') }}</h1>
        <p class="page-sub">{{ t('analytics.subtitle') }}</p>
      </div>
      <div class="tabs">
        <button v-for="d in ([7, 30, 90] as const)" :key="d" class="tab" :class="{ active: range === d }" @click="setRange(d)">
          {{ d }} {{ t('analytics.days') }}
        </button>
      </div>
    </div>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <template v-else-if="data">
      <section class="grid grid-12" style="margin-top: var(--gap)">
        <div class="col-3">
          <div class="panel metric-card">
            <div class="metric-label">{{ t('analytics.todayVisitors') }}</div>
            <div class="metric-value">{{ formatNumber(data.today_visitors) }}</div>
            <div class="metric-note">
              {{ t('analytics.humanOf') }} {{ formatNumber(data.today_human) }}
              · {{ formatNumber(data.today_bot) }} {{ t('analytics.botLabel') }}
            </div>
            <div class="metric-note">
              {{ t('analytics.views') }} {{ formatNumber(data.today_views) }} {{ t('analytics.times') }}
              <span v-if="change !== null" :class="change >= 0 ? 'up' : 'down'">
                {{ change >= 0 ? '+' : '' }}{{ change }}% {{ t('analytics.vsYesterday') }}
              </span>
            </div>
          </div>
        </div>
        <div class="col-3">
          <div class="panel metric-card">
            <div class="metric-label">{{ t('analytics.yesterdayVisitors') }}</div>
            <div class="metric-value">{{ formatNumber(data.yesterday_visitors) }}</div>
            <div class="metric-note">{{ t('analytics.calendarDay') }}</div>
          </div>
        </div>
        <div class="col-3">
          <div class="panel metric-card">
            <div class="metric-label">{{ t('analytics.last7') }}</div>
            <div class="metric-value">{{ formatNumber(data.last7_visitors) }}</div>
            <div class="metric-note">{{ t('analytics.unique') }}</div>
          </div>
        </div>
        <div class="col-3">
          <div class="panel metric-card">
            <div class="metric-label">{{ t('analytics.last30') }}</div>
            <div class="metric-value">{{ formatNumber(data.last30_visitors) }}</div>
            <div class="metric-note">{{ t('analytics.unique') }}</div>
          </div>
        </div>
      </section>

      <section class="panel" style="margin-top: var(--gap)">
        <div class="panel-head">
          <h2 class="panel-title">{{ t('analytics.trendTitle') }}</h2>
          <span class="panel-more">{{ t('analytics.peak') }} {{ formatNumber(maxVisitors) }} {{ t('analytics.people') }}</span>
        </div>
        <div class="panel-body">
          <div v-if="bars.length" class="bar-chart">
            <div v-for="bar in bars" :key="bar.view_date" class="bar-col" :title="`${bar.view_date} · ${bar.visitors} ${t('analytics.visitorsUnit')} / ${bar.views} ${t('analytics.viewsUnit')}`">
              <span class="bar-value">{{ bar.visitors }}</span>
              <div class="bar" :style="{ height: `${bar.pct}%` }"></div>
              <span class="bar-label">{{ shortDate(bar.view_date) }}</span>
            </div>
          </div>
          <p v-else class="state" style="padding: 24px">{{ t('analytics.empty') }}</p>
        </div>
      </section>

      <section class="panel" style="margin-top: var(--gap)">
        <div class="panel-head">
          <h2 class="panel-title">{{ t('analytics.topPages') }}</h2>
          <span class="panel-more">{{ t('analytics.sortedByVisitors') }}</span>
        </div>
        <div class="panel-body" style="padding: 0">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width: 48px">#</th>
                <th>{{ t('analytics.colPath') }}</th>
                <th style="width: 120px; text-align: right">{{ t('analytics.colVisitors') }}</th>
                <th style="width: 120px; text-align: right">{{ t('analytics.colViews') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, index) in data.top_paths" :key="row.path">
                <td class="muted">{{ index + 1 }}</td>
                <td class="path-cell">{{ row.path }}</td>
                <td style="text-align: right">{{ formatNumber(row.visitors) }}</td>
                <td style="text-align: right">{{ formatNumber(row.views) }}</td>
              </tr>
              <tr v-if="!data.top_paths.length">
                <td colspan="4" class="state" style="padding: 24px">{{ t('state.empty.title') }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="panel" style="margin-top: var(--gap)">
        <div class="panel-head">
          <h2 class="panel-title">{{ t('analytics.visitorTitle') }}</h2>
          <span class="panel-more">{{ t('analytics.visitorHint') }}</span>
        </div>
        <div class="panel-body" style="padding: 0">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width: 150px">{{ t('analytics.colIp') }}</th>
                <th style="width: 90px">{{ t('analytics.colKind') }}</th>
                <th>{{ t('analytics.colAgent') }}</th>
                <th style="width: 70px; text-align: right">{{ t('analytics.colViews') }}</th>
                <th style="width: 120px">{{ t('analytics.colLastSeen') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, index) in data.visitors" :key="`${row.ip}-${index}`">
                <td class="path-cell">{{ row.ip || '—' }}</td>
                <td>
                  <span class="chip" :class="row.is_bot ? 'chip-bot' : 'chip-human'">
                    {{ row.is_bot ? t('analytics.botLabel') : t('analytics.humanLabel') }}
                  </span>
                </td>
                <td class="agent-cell">
                  <span class="agent-text" :title="row.user_agent || ''">{{ row.user_agent || '—' }}</span>
                  <span v-if="row.bot_reason" class="reason">{{ row.bot_reason }}</span>
                </td>
                <td style="text-align: right">{{ formatNumber(row.views) }}</td>
                <td class="muted">{{ clockOf(row.last_seen_at) }}</td>
              </tr>
              <tr v-if="!data.visitors.length">
                <td colspan="5" class="state" style="padding: 24px">{{ t('state.empty.title') }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.page-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.metric-card {
  padding: 18px;
  display: grid;
  gap: 6px;
}

.metric-label {
  font-size: 12px;
  color: var(--muted-dim);
}

.metric-value {
  font-family: var(--font-mono);
  font-size: 28px;
  font-weight: 600;
  line-height: 1.1;
}

.metric-note {
  font-size: 11.5px;
  color: var(--muted-dim);
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.metric-note .up {
  color: var(--success);
}

.metric-note .down {
  color: var(--error);
}

/* Bars scale to the window's own peak, so a quiet week still reads as a shape. */
.bar-chart {
  display: flex;
  align-items: flex-end;
  gap: 6px;
  height: 220px;
  padding-top: 18px;
}

.bar-col {
  flex: 1;
  min-width: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  align-items: center;
  gap: 4px;
}

.bar {
  width: 100%;
  max-width: 40px;
  border-radius: 4px 4px 0 0;
  background: linear-gradient(180deg, var(--accent), color-mix(in srgb, var(--accent) 45%, transparent));
  min-height: 3px;
}

.bar-value {
  font-size: 10px;
  color: var(--muted-dim);
  font-family: var(--font-mono);
}

.bar-label {
  font-size: 10px;
  color: var(--muted-dim);
  white-space: nowrap;
}

.path-cell {
  font-family: var(--font-mono);
  font-size: 12px;
  word-break: break-all;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
}

.data-table th,
.data-table td {
  padding: 10px 16px;
  border-bottom: 1px solid var(--border);
  text-align: left;
}

.data-table th {
  font-weight: 550;
  color: var(--muted);
  font-size: 11.5px;
}

.data-table tbody tr:last-child td {
  border-bottom: none;
}

.muted {
  color: var(--muted-dim);
}

/* The verdict has to read at a glance: a crawler row must not look like a
   reader row at a glance. */
.chip-human {
  background: color-mix(in srgb, var(--success) 16%, transparent);
  color: var(--success);
}

.chip-bot {
  background: color-mix(in srgb, var(--warning) 18%, transparent);
  color: var(--warning);
}

.agent-cell {
  max-width: 460px;
}

.agent-text {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--muted);
}

.reason {
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--warning);
}
</style>
