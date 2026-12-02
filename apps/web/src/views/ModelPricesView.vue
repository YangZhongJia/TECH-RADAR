<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { CodingPlanBoard } from '@/types/api'
import DataState from '@/components/DataState.vue'
import VendorMark from '@/components/VendorMark.vue'
import { useRefreshOnVisible } from '@/composables/useRefreshOnVisible'
import { formatNumber, relativeTime } from '@/utils/format'
import { t } from '@/utils/i18n'

const route = useRoute()
const router = useRouter()

function queryValue(value: unknown): string {
  return typeof value === 'string' ? value : ''
}

const q = ref(queryValue(route.query.q))
const region = ref(queryValue(route.query.region))
const board = ref<CodingPlanBoard | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await api.codingPlans({
      q: q.value || undefined,
      region: region.value || undefined,
      limit: 400,
    })
    board.value = res.data
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('plans.loadFailed')
  } finally {
    loading.value = false
  }
}

function updateQuery(patch: Record<string, string | null>) {
  const next = { ...route.query, ...patch }
  for (const key of Object.keys(next)) {
    if (!next[key]) delete next[key]
  }
  router.replace({ query: next })
}

let searchTimer: ReturnType<typeof setTimeout> | undefined
watch(q, (value) => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => updateQuery({ q: value.trim() || null }), 300)
})
watch(
  () => route.query,
  (query) => {
    const nextQ = queryValue(query.q)
    const nextRegion = queryValue(query.region)
    if (nextQ !== q.value) q.value = nextQ
    if (nextRegion !== region.value) region.value = nextRegion
    load()
  },
)

const entries = computed(() => board.value?.entries ?? [])

/** Only the first row of a vendor shows its name, so the group reads as one block. */
function isVendorStart(index: number): boolean {
  if (index === 0) return true
  return entries.value[index].vendor_id !== entries.value[index - 1].vendor_id
}

/** Free tiers are the cheapest row but must not read as "$0.00/mo" noise. */
function priceLabel(price: number): string {
  return price === 0 ? t('plans.free') : `$${price.toFixed(price < 10 ? 2 : 0)}`
}

function regionLabel(value: string): string {
  return value === 'cn' ? t('plans.regionCn') : t('plans.regionGlobal')
}

onMounted(load)
useRefreshOnVisible(load)
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('plans.title') }}</h1>
        <p class="page-sub">{{ t('plans.subtitle') }}</p>
      </div>
    </header>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <template v-else-if="board">
      <section class="panel" style="margin-bottom: var(--gap)">
        <div class="panel-body" style="display: flex; flex-wrap: wrap; gap: 24px; align-items: baseline">
          <span class="metric-label">
            {{ t('plans.totalPlans') }}
            <strong class="metric-value" style="font-size: 16px">{{ formatNumber(board.total) }}</strong>
          </span>
          <span class="metric-label">
            {{ t('plans.totalVendors') }}
            <strong class="metric-value" style="font-size: 16px">
              {{ formatNumber(new Set(entries.map((e) => e.vendor_id)).size) }}
            </strong>
          </span>
          <span class="metric-window" style="margin-left: auto">
            {{ t('plans.verifiedAt') }}
            {{ board.verified_at ? board.verified_at : board.observed_at ? relativeTime(board.observed_at) : '—' }}
          </span>
        </div>
      </section>

      <div class="panel">
        <div class="toolbar">
          <input
            v-model="q"
            class="input"
            type="search"
            :placeholder="t('plans.searchPlaceholder')"
            style="flex: 1; min-width: 180px"
          />
          <select
            class="select"
            :value="region"
            :aria-label="t('plans.regionFilter')"
            @change="updateQuery({ region: ($event.target as HTMLSelectElement).value || null })"
          >
            <option value="">{{ t('plans.allRegions') }}</option>
            <option v-for="r in board.regions" :key="r" :value="r">{{ regionLabel(r) }}</option>
          </select>
        </div>

        <DataState
          v-if="!entries.length"
          state="empty"
          :title="t('plans.emptyTitle')"
          :message="t('plans.emptyMessage')"
        />
        <div v-else class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th style="width: 40px">#</th>
                <th style="width: 44px"></th>
                <th>{{ t('plans.colVendor') }}</th>
                <th>{{ t('plans.colPlan') }}</th>
                <th class="num">{{ t('plans.colPrice') }}</th>
                <th>{{ t('plans.colIncluded') }}</th>
                <th>{{ t('plans.colLimits') }}</th>
                <th>{{ t('plans.colSource') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="(entry, index) in entries"
                :key="`${entry.vendor_id}-${entry.plan_name}`"
                :class="{ 'plan-group-start': isVendorStart(index) }"
              >
                <td class="num" style="color: var(--muted)">{{ index + 1 }}</td>
                <td>
                  <VendorMark
                    v-if="isVendorStart(index)"
                    :vendor-id="entry.vendor_id"
                    :name="entry.vendor_name"
                    :size="26"
                  />
                </td>
                <td style="min-width: 0">
                  <template v-if="isVendorStart(index)">
                    <span style="display: block">{{ entry.vendor_name }}</span>
                    <span class="chip" style="margin-top: 4px">{{ regionLabel(entry.region) }}</span>
                  </template>
                  <span v-else style="color: var(--muted-dim)">↳</span>
                </td>
                <td>{{ entry.plan_name }}</td>
                <td class="num">
                  <strong>{{ priceLabel(entry.price_usd) }}</strong>
                  <span v-if="entry.price_original" style="display: block; font-size: 11px; color: var(--muted-dim)">
                    {{ entry.price_original }}
                  </span>
                </td>
                <td style="max-width: 320px; font-size: 12.5px; color: var(--muted)">{{ entry.included || '—' }}</td>
                <td style="max-width: 260px; font-size: 12.5px; color: var(--muted)">{{ entry.limits || '—' }}</td>
                <td>
                  <a v-if="entry.source_url" :href="entry.source_url" target="_blank" rel="noopener noreferrer">↗</a>
                  <span v-else>—</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <p class="chart-note" style="padding: 14px 16px 14px">{{ t('plans.sourceNote') }}</p>
      </div>
    </template>
  </div>
</template>

<style scoped>
/* A vendor's tiers read as one block: a hairline above each new vendor keeps the
   group visible without turning the table into a set of separate cards. */
.plan-group-start td {
  border-top: 1px solid var(--border);
}

.plan-group-start:first-child td {
  border-top: none;
}
</style>
