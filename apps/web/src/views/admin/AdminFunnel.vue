<script setup lang="ts">
/**
 * Growth funnel for the /testing channel.
 *
 * Numbers and rates come from one endpoint; the source table is the same
 * window, so the totals and the per-source rows always agree.
 */
import { computed, onMounted, ref } from 'vue'
import { adminApi, ApiError } from '@/api/client'
import type { FunnelData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatNumber } from '@/utils/format'
import { t } from '@/utils/i18n'

const RANGES = [7, 30, 90] as const

const days = ref<number>(30)
const data = ref<FunnelData | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)

const rates = computed(() => {
  const value = data.value
  if (!value) return []
  return [
    { key: 'visitToSubmit', value: value.rates.visit_to_submit },
    { key: 'submitToConfirm', value: value.rates.submit_to_confirm },
    { key: 'confirmToUnsub', value: value.rates.confirm_to_unsub },
  ]
})

const stages = computed(() => {
  const value = data.value
  if (!value) return []
  return [
    { key: 'visits', value: value.visits },
    { key: 'subscribeViews', value: value.subscribe_views },
    { key: 'submits', value: value.submits },
    { key: 'confirms', value: value.confirms },
    { key: 'unsubscribes', value: value.unsubscribes },
  ]
})

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await adminApi.funnel(days.value)
    data.value = res.data
  } catch (err) {
    data.value = null
    error.value = err instanceof ApiError ? err.message : t('afun.loadFailed')
  } finally {
    loading.value = false
  }
}

function setRange(next: number) {
  if (days.value === next) return
  days.value = next
  load()
}

onMounted(load)
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('afun.title') }}</h1>
        <p class="page-sub">{{ t('afun.subtitle') }}</p>
      </div>
      <div class="tabs" role="tablist" :aria-label="t('afun.title')">
        <button
          v-for="range in RANGES"
          :key="range"
          class="tab"
          :class="{ active: days === range }"
          type="button"
          role="tab"
          :aria-selected="days === range"
          @click="setRange(range)"
        >
          {{ t(`afun.days${range}`) }}
        </button>
      </div>
    </header>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <template v-else-if="data">
      <div class="stat-grid">
        <div v-for="stage in stages" :key="stage.key" class="panel stat-card">
          <span class="stat-label">{{ t(`afun.${stage.key}`) }}</span>
          <strong class="stat-value">{{ formatNumber(stage.value) }}</strong>
        </div>
      </div>

      <div class="rate-row">
        <div v-for="rate in rates" :key="rate.key" class="panel rate-card">
          <span class="stat-label">{{ t(`afun.${rate.key}`) }}</span>
          <strong class="rate-value">{{ rate.value }}%</strong>
        </div>
      </div>

      <section class="panel">
        <div class="panel-head">
          <h2 class="panel-title">{{ t('afun.sources') }}</h2>
          <span class="panel-more">{{ data.range_days }} {{ t('analytics.days') }}</span>
        </div>
        <DataState
          v-if="!data.sources.length"
          state="empty"
          :title="t('afun.emptySources')"
          :message="t('afun.note')"
        />
        <div v-else class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th>{{ t('afun.colSource') }}</th>
                <th class="num">{{ t('afun.colVisits') }}</th>
                <th class="num">{{ t('afun.colSubmits') }}</th>
                <th class="num">{{ t('afun.colConfirms') }}</th>
                <th class="num">{{ t('afun.colRate') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="source in data.sources" :key="source.source">
                <td class="mono">{{ source.source }}</td>
                <td class="num">{{ formatNumber(source.visits) }}</td>
                <td class="num">{{ formatNumber(source.submits) }}</td>
                <td class="num">{{ formatNumber(source.confirms) }}</td>
                <td class="num">{{ source.confirm_rate }}%</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <p class="note">{{ t('afun.note') }}</p>
    </template>
  </div>
</template>

<style scoped>
.stat-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 10px;
  margin-bottom: var(--gap);
}

.stat-card {
  display: grid;
  gap: 6px;
  padding: 14px 16px;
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

.rate-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 10px;
  margin-bottom: var(--gap);
}

.rate-card {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 16px;
}

.rate-value {
  font-family: var(--font-mono);
  font-size: 17px;
  color: var(--cyan);
  font-variant-numeric: tabular-nums;
}

.mono {
  font-family: var(--font-mono);
  font-size: 12px;
}

.table {
  min-width: 720px;
}

.note {
  margin-top: var(--gap);
  color: var(--muted);
  font-size: 12px;
  line-height: 1.7;
}
</style>
