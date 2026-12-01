<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { SearchResults, Topic } from '@/types/api'
import DataState from '@/components/DataState.vue'
import TopicGrid from '@/components/TopicGrid.vue'
import SourceAvatar from '@/components/SourceAvatar.vue'
import { categoryName, formatCompact, relativeTime } from '@/utils/format'
import { t } from '@/utils/i18n'

interface ResultRow {
  title: string
  desc: string
  metric: string
  href: string
  avatar: string | null
}

interface ResultGroup {
  key: string
  titleKey: string
  rows: ResultRow[]
}

const route = useRoute()
const router = useRouter()

function routeText(value: unknown): string {
  return typeof value === 'string' ? value : ''
}

const term = ref(routeText(route.query.q))
const query = ref(routeText(route.query.q).trim())
const results = ref<SearchResults | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)
const topics = ref<Topic[]>([])
const topicsError = ref<string | null>(null)

let inputTimer: ReturnType<typeof setTimeout> | undefined

const hotTopics = computed(() =>
  [...topics.value].sort((a, b) => b.count - a.count).slice(0, 8),
)

const groups = computed<ResultGroup[]>(() => {
  const data = results.value
  if (!data) return []
  return [
    {
      key: 'projects',
      titleKey: 'searchPage.groupProjects',
      rows: data.projects.map((project) => ({
        title: project.name,
        desc: project.one_liner_zh || project.description_zh || project.full_name,
        metric: `★ ${formatCompact(project.stars)}`,
        href: `/projects/${project.slug}`,
        avatar: project.avatar_url,
      })),
    },
    {
      key: 'intelligence',
      titleKey: 'searchPage.groupIntel',
      rows: data.intelligence.map((item) => ({
        title: item.title,
        desc: item.summary,
        metric: relativeTime(item.published_at ?? item.collected_at),
        href: `/intelligence/${item.slug}`,
        avatar: null,
      })),
    },
    {
      key: 'agents',
      titleKey: 'searchPage.groupAgents',
      rows: data.agents.map((agent) => ({
        title: agent.name,
        desc: agent.one_liner_zh || agent.description_zh || `${agent.agent_type} · ${categoryName(agent.category)}`,
        metric: `★ ${formatCompact(agent.stars)}`,
        href: `/agents/${agent.slug}`,
        avatar: agent.avatar_url,
      })),
    },
    {
      key: 'models',
      titleKey: 'searchPage.groupModels',
      rows: data.models.map((model) => ({
        title: model.display_name,
        desc: model.description_zh || `${model.provider} · ${model.model_family ?? categoryName(model.category)}`,
        metric: model.downloads === null ? model.provider : `↓ ${formatCompact(model.downloads)}`,
        href: `/models/${model.slug}`,
        avatar: model.avatar_url,
      })),
    },
  ].filter((group) => group.rows.length > 0)
})

const resultCount = computed(() => groups.value.reduce((sum, group) => sum + group.rows.length, 0))

function syncQuery(text: string) {
  const next = text.trim()
  const current = routeText(route.query.q)
  if (next.length >= 2) {
    if (next !== current) router.replace({ query: { ...route.query, q: next } })
    return
  }
  if (current) {
    const rest = { ...route.query }
    delete rest.q
    router.replace({ query: rest })
  }
}

watch(term, (value) => {
  clearTimeout(inputTimer)
  inputTimer = setTimeout(() => syncQuery(value), 300)
})

watch(
  () => routeText(route.query.q),
  (value) => {
    if (value === term.value) {
      query.value = value.trim()
      return
    }
    // The query is dropped from the address bar below 2 characters; that
    // removal must not wipe the text still being typed.
    if (value === '' && term.value.trim().length < 2) return
    term.value = value
    query.value = value.trim()
  },
)

let searchSeq = 0

async function search(text: string) {
  const seq = ++searchSeq
  if (text.length < 2) {
    results.value = null
    loading.value = false
    error.value = null
    return
  }
  loading.value = true
  error.value = null
  try {
    const res = await api.search(text)
    if (seq !== searchSeq) return
    results.value = res.data
  } catch (err) {
    if (seq !== searchSeq) return
    results.value = null
    error.value = err instanceof ApiError ? err.message : t('search.failed')
  } finally {
    if (seq === searchSeq) loading.value = false
  }
}

watch(query, (value) => {
  search(value)
}, { immediate: true })

onMounted(async () => {
  try {
    const res = await api.topics()
    topics.value = res.data
  } catch (err) {
    topicsError.value = err instanceof ApiError ? err.message : t('searchPage.loadTopicsFailed')
  }
})
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('searchPage.title') }}</h1>
        <p class="page-sub">{{ t('searchPage.subtitle') }}</p>
      </div>
    </header>

    <div class="panel" style="margin-bottom: var(--gap)">
      <div class="panel-body">
        <input
          v-model="term"
          class="input"
          type="search"
          :placeholder="t('searchPage.placeholder')"
          :aria-label="t('searchPage.inputLabel')"
          style="width: 100%"
        />
        <p class="chart-note" style="padding-top: 8px">
          {{ t('searchPage.note') }}
        </p>
      </div>
    </div>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <template v-else-if="query.length >= 2">
      <DataState
        v-if="results && !resultCount"
        state="empty"
        :title="t('searchPage.emptyTitlePrefix') + query + t('searchPage.emptyTitleSuffix')"
        :message="t('searchPage.emptyMessage')"
      />
      <template v-else-if="results">
        <section v-for="group in groups" :key="group.key" class="panel" style="margin-bottom: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">{{ t(group.titleKey) }}</h2>
            <span class="chip" style="margin-left: 4px">{{ group.rows.length }}</span>
          </div>
          <div>
            <RouterLink v-for="(row, index) in group.rows" :key="row.href" :to="row.href" class="rank-row compact">
              <span class="rank-num">{{ index + 1 }}</span>
              <SourceAvatar :src="row.avatar" :name="row.title" />
              <div class="rank-main">
                <div class="rank-name">{{ row.title }}</div>
                <div class="rank-desc">{{ row.desc }}</div>
              </div>
              <span class="rank-metric">{{ row.metric }}</span>
            </RouterLink>
          </div>
        </section>
        <p class="chart-note">
          {{ t('searchPage.resultsPrefix') }} {{ resultCount }} {{ t('searchPage.resultsSuffix') }}
        </p>
      </template>
    </template>
    <template v-else>
      <section class="panel">
        <div class="panel-head">
          <h2 class="panel-title">{{ t('searchPage.hotTopics') }}</h2>
          <RouterLink class="panel-more" to="/topics">{{ t('searchPage.allTopics') }}</RouterLink>
        </div>
        <div class="panel-body">
          <p class="chart-note" style="padding-bottom: 12px">
            {{ query.length ? t('searchPage.promptPartial') : t('searchPage.promptEmpty') }}{{ t('searchPage.promptTail') }}
          </p>
          <DataState v-if="topicsError" state="error" :message="topicsError" />
          <DataState v-else-if="!hotTopics.length" state="empty" :title="t('searchPage.emptyTopicsTitle')" :message="t('searchPage.emptyTopicsMessage')" />
          <TopicGrid v-else :topics="hotTopics" dense />
        </div>
      </section>
    </template>
  </div>
</template>
