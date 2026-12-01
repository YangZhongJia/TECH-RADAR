<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { AgentData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatCompact } from '@/utils/format'
import SourceAvatar from '@/components/SourceAvatar.vue'
import { t } from '@/utils/i18n'

const route = useRoute()
const router = useRouter()

function queryValue(value: unknown): string {
  return typeof value === 'string' ? value : ''
}

const q = ref(queryValue(route.query.q))
const category = ref(queryValue(route.query.category))
const agents = ref<AgentData[]>([])
const categoryKeys = ref<string[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

const categoryLabels: Record<string, string> = {
  coding: 'agents.catCoding',
  browser: 'agents.catBrowser',
  desktop: 'agents.catDesktop',
  research: 'agents.catResearch',
  workflow: 'agents.catWorkflow',
}

function categoryLabel(key: string): string {
  return categoryLabels[key] ? t(categoryLabels[key]) : key
}

const agentTypeLabels: Record<string, string> = {
  'coding-agent': 'agents.typeCoding',
  'browser-agent': 'agents.typeBrowser',
  'desktop-agent': 'agents.typeDesktop',
  'research-agent': 'agents.typeResearch',
  'workflow-agent': 'agents.typeWorkflow',
}

function agentTypeLabel(key: string): string {
  return agentTypeLabels[key] ? t(agentTypeLabels[key]) : key
}

const tabs = computed(() => [
  { key: '', label: t('agents.all') },
  ...categoryKeys.value.map((key) => ({ key, label: categoryLabel(key) })),
])

function deriveCategories(items: AgentData[]): string[] {
  return Array.from(new Set(items.map((item) => item.category).filter(Boolean))).sort()
}

let debounceTimer: ReturnType<typeof setTimeout> | undefined
let requestSeq = 0
let syncingFromRoute = false

async function fetchAgents() {
  const seq = ++requestSeq
  loading.value = true
  error.value = null
  try {
    const res = await api.agents({
      q: q.value || undefined,
      category: category.value || undefined,
      page_size: 60,
    })
    if (seq !== requestSeq) return
    agents.value = res.data
    if (!categoryKeys.value.length) categoryKeys.value = deriveCategories(res.data)
  } catch (err) {
    if (seq !== requestSeq) return
    error.value = err instanceof ApiError ? err.message : t('agents.loadFailed')
    agents.value = []
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

async function init() {
  const seq = ++requestSeq
  loading.value = true
  error.value = null
  try {
    const res = await api.agents({ page_size: 100 })
    if (seq !== requestSeq) return
    categoryKeys.value = deriveCategories(res.data)
    if (q.value || category.value) {
      loading.value = false
      await fetchAgents()
    } else {
      agents.value = res.data
      loading.value = false
    }
  } catch (err) {
    if (seq !== requestSeq) return
    error.value = err instanceof ApiError ? err.message : t('agents.loadFailed')
    loading.value = false
  }
}

function syncQuery() {
  const query: Record<string, string> = {}
  if (q.value) query.q = q.value
  if (category.value) query.category = category.value
  void router.replace({ query })
}

function selectCategory(key: string) {
  if (category.value === key) return
  category.value = key
}

watch(q, () => {
  if (syncingFromRoute) return
  if (debounceTimer) clearTimeout(debounceTimer)
  debounceTimer = setTimeout(() => {
    syncQuery()
    void fetchAgents()
  }, 300)
})

watch(category, () => {
  if (syncingFromRoute) return
  syncQuery()
  void fetchAgents()
})

watch(
  () => [route.query.q, route.query.category],
  ([nextQ, nextCategory]) => {
    const qValue = queryValue(nextQ)
    const categoryValue = queryValue(nextCategory)
    if (qValue === q.value && categoryValue === category.value) return
    syncingFromRoute = true
    q.value = qValue
    category.value = categoryValue
    void fetchAgents()
    setTimeout(() => {
      syncingFromRoute = false
    })
  },
)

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
        <h1 class="page-title">{{ t('agents.title') }}</h1>
        <p class="page-sub">{{ t('agents.subtitle') }}</p>
      </div>
      <RouterLink class="btn btn-ghost btn-sm" to="/rankings">{{ t('common.viewRankings') }}</RouterLink>
    </div>

    <div class="panel" style="margin-bottom: var(--gap)">
      <div class="panel-body" style="display: flex; gap: 10px; align-items: flex-start">
        <span class="chip warning">{{ t('agents.dataNote') }}</span>
        <span style="font-size: 12.5px; color: var(--muted); line-height: 1.6">
          {{ t('agents.notePre') }}<strong style="color: var(--fg)">{{ t('agents.noteStrong') }}</strong>{{ t('agents.notePost') }}
        </span>
      </div>
    </div>

    <div class="panel">
      <div class="toolbar">
        <input
          v-model="q"
          class="input"
          style="width: min(100%, 280px)"
          type="search"
          :placeholder="t('agents.searchPlaceholder')"
          :aria-label="t('agents.searchLabel')"
        />
        <div class="tabs" role="tablist" :aria-label="t('agents.categoryLabel')">
          <button
            v-for="tab in tabs"
            :key="tab.key"
            class="tab"
            :class="{ active: category === tab.key }"
            role="tab"
            :aria-selected="category === tab.key"
            @click="selectCategory(tab.key)"
          >
            {{ tab.label }}
          </button>
        </div>
      </div>

      <DataState v-if="loading" state="loading" />
      <DataState v-else-if="error" state="error" :message="error" />
      <DataState
        v-else-if="!agents.length"
        state="empty"
        :title="t('agents.emptyTitle')"
        :message="q || category ? t('agents.emptyFiltered') : t('agents.emptyNoData')"
      />
      <div v-else class="panel-body">
        <div class="card-grid">
          <RouterLink v-for="agent in agents" :key="agent.slug" :to="`/agents/${agent.slug}`" class="project-card">
            <div class="project-card-head">
              <SourceAvatar :src="agent.avatar_url" :name="agent.name" />
              <div style="min-width: 0">
                <div class="project-card-title">{{ agent.name }}</div>
                <div class="project-card-owner">{{ categoryLabel(agent.category) }}</div>
              </div>
              <span class="chip" :class="agent.open_source ? 'success' : ''" style="margin-left: auto">
                {{ agent.open_source ? t('agents.openSource') : t('agents.closedSource') }}
              </span>
            </div>
            <p class="project-card-desc">{{ agent.one_liner_zh || t('agents.noSummary') }}</p>
            <div v-if="agent.tags.length" style="display: flex; flex-wrap: wrap; gap: 5px">
              <span v-for="tag in agent.tags.slice(0, 4)" :key="tag" class="chip">{{ tag }}</span>
            </div>
            <div class="project-card-foot">
              <span>★ {{ formatCompact(agent.stars) }}</span>
              <span v-if="agent.agent_type" style="margin-left: auto">{{ agentTypeLabel(agent.agent_type) }}</span>
            </div>
          </RouterLink>
        </div>
      </div>
    </div>
  </div>
</template>
