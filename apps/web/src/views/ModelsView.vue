<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { ModelData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatCompact } from '@/utils/format'
import SourceAvatar from '@/components/SourceAvatar.vue'
import { t } from '@/utils/i18n'

const route = useRoute()
const router = useRouter()

function queryValue(value: unknown): string {
  return typeof value === 'string' ? value : ''
}

const sortOptions = [
  { key: 'likes', labelKey: 'models.sortLikes' },
  { key: 'downloads', labelKey: 'models.sortDownloads' },
  { key: 'name', labelKey: 'models.sortName' },
  { key: 'heat', labelKey: 'models.sortHeat' },
]

const q = ref(queryValue(route.query.q))
const provider = ref(queryValue(route.query.provider))
const sort = ref(queryValue(route.query.sort) || 'likes')
const models = ref<ModelData[]>([])
const providers = ref<string[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
type Leaderboard = Awaited<ReturnType<typeof api.benchmarkLeaderboard>>['data']
const tab = ref<'directory' | 'swebench'>('directory')
const board = ref<Leaderboard | null>(null)
const boardLoading = ref(false)
const boardError = ref<string | null>(null)

async function loadBoard() {
  if (board.value) return
  boardLoading.value = true
  boardError.value = null
  try {
    const res = await api.benchmarkLeaderboard('swebench_verified')
    board.value = res.data
  } catch (err) {
    boardError.value = err instanceof ApiError ? err.message : t('models.boardLoadFailed')
  } finally {
    boardLoading.value = false
  }
}

function selectTab(next: 'directory' | 'swebench') {
  tab.value = next
  if (next === 'swebench') void loadBoard()
}

let debounceTimer: ReturnType<typeof setTimeout> | undefined
let requestSeq = 0
let syncingFromRoute = false

async function fetchModels() {
  const seq = ++requestSeq
  loading.value = true
  error.value = null
  try {
    const res = await api.models({
      q: q.value || undefined,
      provider: provider.value || undefined,
      sort: sort.value,
      page_size: 100,
    })
    if (seq !== requestSeq) return
    models.value = res.data
    if (!providers.value.length) {
      providers.value = Array.from(new Set(res.data.map((item) => item.provider).filter(Boolean))).sort()
    }
  } catch (err) {
    if (seq !== requestSeq) return
    error.value = err instanceof ApiError ? err.message : t('models.loadFailed')
    models.value = []
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

async function init() {
  const seq = ++requestSeq
  loading.value = true
  error.value = null
  try {
    const res = await api.models({ sort: 'likes', page_size: 100 })
    if (seq !== requestSeq) return
    providers.value = Array.from(new Set(res.data.map((item) => item.provider).filter(Boolean))).sort()
    if (q.value || provider.value || sort.value !== 'likes') {
      loading.value = false
      await fetchModels()
    } else {
      models.value = res.data
      loading.value = false
    }
  } catch (err) {
    if (seq !== requestSeq) return
    error.value = err instanceof ApiError ? err.message : t('models.loadFailed')
    loading.value = false
  }
}

function syncQuery() {
  const query: Record<string, string> = {}
  if (q.value) query.q = q.value
  if (provider.value) query.provider = provider.value
  if (sort.value !== 'likes') query.sort = sort.value
  void router.replace({ query })
}

watch(q, () => {
  if (syncingFromRoute) return
  if (debounceTimer) clearTimeout(debounceTimer)
  debounceTimer = setTimeout(() => {
    syncQuery()
    void fetchModels()
  }, 300)
})

watch([provider, sort], () => {
  if (syncingFromRoute) return
  syncQuery()
  void fetchModels()
})

watch(
  () => [route.query.q, route.query.provider, route.query.sort],
  ([nextQ, nextProvider, nextSort]) => {
    const qValue = queryValue(nextQ)
    const providerValue = queryValue(nextProvider)
    const sortValue = queryValue(nextSort) || 'likes'
    if (qValue === q.value && providerValue === provider.value && sortValue === sort.value) return
    syncingFromRoute = true
    q.value = qValue
    provider.value = providerValue
    sort.value = sortValue
    void fetchModels()
    setTimeout(() => {
      syncingFromRoute = false
    })
  },
)

const resultHint = computed(() => {
  const filters: string[] = []
  if (q.value) filters.push(`${t('models.filterKeyword')}: ${q.value}`)
  if (provider.value) filters.push(`${t('models.filterProvider')}: ${provider.value}`)
  return filters.length ? `${t('models.filterCurrent')} ${filters.join(' · ')}` : t('models.showingAll')
})

onMounted(() => {
  void init()
})

onBeforeUnmount(() => {
  if (debounceTimer) clearTimeout(debounceTimer)
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1 class="page-title">{{ t('models.title') }}</h1>
        <p class="page-sub">{{ t('models.subtitle') }}</p>
      </div>
      <RouterLink class="btn btn-ghost btn-sm" to="/rankings">{{ t('common.viewRankings') }}</RouterLink>
    </div>

    <div class="panel" style="margin-bottom: var(--gap)">
      <div class="panel-body" style="display: flex; gap: 10px; align-items: flex-start">
        <span class="chip warning">{{ t('agents.dataNote') }}</span>
        <span style="font-size: 12.5px; color: var(--muted); line-height: 1.6">
          {{ t('models.notePre') }}<strong style="color: var(--fg)">{{ t('models.noteStrong') }}</strong>{{ t('models.notePost') }}
        </span>
      </div>
    </div>

    <div class="tabs" role="tablist" style="margin-bottom: 14px">
      <button class="tab" :class="{ active: tab === 'directory' }" role="tab" :aria-selected="tab === 'directory'" @click="selectTab('directory')">
        {{ t('models.tabDirectory') }}
      </button>
      <button class="tab" :class="{ active: tab === 'swebench' }" role="tab" :aria-selected="tab === 'swebench'" @click="selectTab('swebench')">
        SWE-bench Verified
      </button>
    </div>

    <div v-if="tab === 'swebench'" class="panel">
      <DataState v-if="boardLoading" state="loading" />
      <DataState v-else-if="boardError" state="error" :message="boardError" />
      <DataState
        v-else-if="!board || !board.groups.length"
        state="empty"
        :title="t('models.boardEmptyTitle')"
        :message="t('models.boardEmptyMessage')"
      />
      <template v-else>
        <div class="panel-head">
          <h2 class="panel-title">{{ board.name }}</h2>
          <span class="chip" style="margin-left: auto">{{ board.publisher }}</span>
          <a v-if="board.methodology_url" class="panel-more" :href="board.methodology_url" target="_blank" rel="noopener noreferrer">{{ t('models.methodologyLink') }}</a>
        </div>
        <div class="panel-body">
          <p style="font-size: 12.5px; color: var(--muted); line-height: 1.65">{{ board.description }}</p>
          <p style="font-size: 12px; color: var(--warning); margin-top: 8px">{{ board.note }}</p>
        </div>
        <div v-for="group in board.groups" :key="group.model_version" class="table-wrap">
          <div class="toolbar" style="border-top: 1px solid var(--border)">
            <span class="chip accent">{{ t('models.agentConfig') }} {{ group.model_version }}</span>
            <span class="chart-note" style="padding: 0">{{ group.entries.length }} {{ t('models.runsUnit') }}</span>
          </div>
          <table class="table">
            <thead>
              <tr>
                <th style="width: 44px">#</th>
                <th>{{ t('models.colModel') }}</th>
                <th>{{ t('models.colProvider') }}</th>
                <th class="num">{{ t('models.colResolved') }}</th>
                <th class="num">{{ t('models.colReasoning') }}</th>
                <th class="num">{{ t('models.colCost') }}</th>
                <th>{{ t('models.colSource') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="entry in group.entries" :key="`${entry.slug}-${entry.source_url}`">
                <td class="num" style="text-align: left">{{ entry.rank ?? '—' }}</td>
                <td><RouterLink :to="`/models/${entry.slug}`">{{ entry.name }}</RouterLink></td>
                <td style="color: var(--muted)">{{ entry.provider }}</td>
                <td class="num">{{ entry.score.toFixed(1) }}</td>
                <td class="num">{{ entry.reasoning_effort || '—' }}</td>
                <td class="num">{{ entry.cost_usd ? `$${entry.cost_usd.toFixed(0)}` : '—' }}</td>
                <td><a :href="entry.source_url" target="_blank" rel="noopener noreferrer" style="color: var(--cyan); font-size: 12px">{{ t('models.runRecord') }}</a></td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="chart-note">{{ t('models.boardNote') }}</p>
      </template>
    </div>

    <div v-else class="panel">
      <div class="toolbar">
        <input
          v-model="q"
          class="input"
          style="width: min(100%, 260px)"
          type="search"
          :placeholder="t('models.searchPlaceholder')"
          :aria-label="t('models.searchLabel')"
        />
        <select v-model="provider" class="select" :aria-label="t('models.providerFilter')">
          <option value="">{{ t('common.allProviders') }}</option>
          <option v-for="item in providers" :key="item" :value="item">{{ item }}</option>
        </select>
        <select v-model="sort" class="select" :aria-label="t('models.sortLabel')">
          <option v-for="item in sortOptions" :key="item.key" :value="item.key">{{ t(item.labelKey) }}</option>
        </select>
        <span class="chart-note" style="padding: 0 0 0 4px">{{ resultHint }}</span>
      </div>

      <DataState v-if="loading" state="loading" />
      <DataState v-else-if="error" state="error" :message="error" />
      <DataState
        v-else-if="!models.length"
        state="empty"
        :title="t('models.emptyTitle')"
        :message="q || provider ? t('models.emptyFiltered') : t('agents.emptyNoData')"
      />
      <div v-else class="panel-body">
        <div class="card-grid">
          <RouterLink v-for="model in models" :key="model.slug" :to="`/models/${model.slug}`" class="project-card">
            <div class="project-card-head">
              <SourceAvatar :src="model.avatar_url" :name="model.display_name" />
              <div style="min-width: 0">
                <div class="project-card-title">{{ model.display_name }}</div>
                <div class="project-card-owner">{{ model.provider }}</div>
              </div>
            </div>
            <p class="project-card-desc">{{ model.description_zh || t('models.noDescription') }}</p>
            <div style="display: flex; flex-wrap: wrap; gap: 5px">
              <span v-if="model.open_weights !== null" class="chip" :class="model.open_weights ? 'success' : ''">
                {{ model.open_weights ? t('models.openWeights') : t('models.closedWeights') }}
              </span>
              <span v-else class="chip">{{ t('models.weightsUnlabeled') }}</span>
              <span v-if="model.license_name" class="chip">{{ model.license_name }}</span>
              <span v-if="model.context_window" class="chip">{{ formatCompact(model.context_window) }} tokens</span>
            </div>
            <div class="project-card-foot">
              <span>{{ formatCompact(model.downloads) }} {{ t('models.downloads') }}</span>
              <span>♥ {{ formatCompact(model.likes) }}</span>
            </div>
          </RouterLink>
        </div>
      </div>
    </div>
  </div>
</template>
