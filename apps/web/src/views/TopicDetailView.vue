<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { ProjectCardData, Topic } from '@/types/api'
import DataState from '@/components/DataState.vue'
import ProjectCard from '@/components/ProjectCard.vue'
import { t } from '@/utils/i18n'
import { topicDescription, topicName } from '@/utils/topics'

const route = useRoute()
const router = useRouter()

const topics = ref<Topic[]>([])
const topicsLoaded = ref(false)
const projects = ref<ProjectCardData[]>([])
const total = ref(0)
const loading = ref(true)
const error = ref<string | null>(null)
const pageSize = 24

const key = computed(() => String(route.params.key ?? ''))
const sort = computed(() => String(route.query.sort ?? 'heat'))
const page = computed(() => {
  const value = Number(route.query.page ?? 1)
  return Number.isFinite(value) && value >= 1 ? Math.floor(value) : 1
})

const topic = computed<Topic | undefined>(() => topics.value.find((item) => item.key === key.value))

const sorts = [
  { key: 'heat', labelKey: 'projects.sortHeat' },
  { key: 'growth_24h', labelKey: 'projects.sortGrowth24' },
  { key: 'growth_7d', labelKey: 'projects.sortGrowth7' },
  { key: 'stars', labelKey: 'projects.sortStars' },
  { key: 'new', labelKey: 'projects.sortNew' },
]

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))

function updateQuery(patch: Record<string, string | null>) {
  const query: Record<string, string> = {}
  for (const [name, value] of Object.entries(route.query)) {
    if (typeof value === 'string') query[name] = value
  }
  for (const [name, value] of Object.entries(patch)) {
    if (value === null || value === '') delete query[name]
    else query[name] = value
  }
  router.replace({ query })
}

function selectSort(next: string) {
  if (next === sort.value) return
  updateQuery({ sort: next === 'heat' ? null : next, page: null })
}

function changePage(next: number) {
  const target = Math.min(Math.max(1, next), totalPages.value)
  if (target === page.value) return
  updateQuery({ page: target > 1 ? String(target) : null })
}

let loadSeq = 0

async function load() {
  const seq = ++loadSeq
  loading.value = true
  error.value = null
  try {
    if (!topicsLoaded.value) {
      const res = await api.topics()
      if (seq !== loadSeq) return
      topics.value = res.data
      topicsLoaded.value = true
    }
    if (!topic.value) {
      if (seq !== loadSeq) return
      projects.value = []
      total.value = 0
      return
    }
    const res = await api.projects({
      topic: topic.value.key,
      sort: sort.value,
      page: page.value,
      page_size: pageSize,
    })
    if (seq !== loadSeq) return
    projects.value = res.data
    total.value = res.meta.total ?? res.data.length
  } catch (err) {
    if (seq !== loadSeq) return
    error.value = err instanceof ApiError ? err.message : t('topic.loadFailed')
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

watch([key, sort, page], () => {
  load()
}, { immediate: true })
const compareList = ref<string[]>([])
function addToCompare(slug: string) {
  if (!compareList.value.includes(slug)) compareList.value.push(slug)
  compareList.value = compareList.value.slice(-4)
  router.push({ name: 'compare', query: { repos: compareList.value.join(',') } })
}

</script>

<template>
  <div class="page">
    <header class="page-head">
      <div style="min-width: 0">
        <RouterLink class="inline-link" to="/topics">{{ t('topic.backToIndex') }}</RouterLink>
        <h1 class="page-title" style="margin-top: 6px">{{ topic ? topicName(topic.key) : key }}</h1>
        <p class="page-sub">
          <template v-if="topic">{{ topicDescription(topic.key, topic.description) }} · {{ t('topic.countPrefix') }} {{ total }} {{ t('topic.countSuffix') }}</template>
          {{ t('topic.note') }}
        </p>
      </div>
      <span class="chip">{{ key }}</span>
    </header>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState
      v-else-if="!topic"
      state="empty"
      :title="t('topic.notFoundPrefix') + key + t('topic.notFoundSuffix')"
      :message="t('topic.notFoundMessage')"
    />
    <div v-else class="panel">
      <div class="toolbar">
        <div class="tabs" role="group" :aria-label="t('common.sort')">
          <button
            v-for="item in sorts"
            :key="item.key"
            class="tab"
            :class="{ active: sort === item.key }"
            @click="selectSort(item.key)"
          >
            {{ t(item.labelKey) }}
          </button>
        </div>
        <span class="metric-window" style="margin-left: auto">{{ total }} {{ t('topic.projectsUnit') }} · {{ t('common.page') }} {{ page }} / {{ totalPages }}{{ t('common.pageSuffix') }}</span>
      </div>

      <div class="panel-body">
        <DataState
          v-if="!projects.length"
          state="empty"
          :title="t('topic.emptyTitle')"
          :message="t('topic.emptyMessage')"
        />
        <div v-else class="card-grid">
          <ProjectCard
            v-for="project in projects"
            :key="project.slug"
            :project="project"
            :badge-key="key"
            @compare="addToCompare"
          />
        </div>
      </div>

      <div v-if="projects.length && total > pageSize" class="toolbar" style="border-top: 1px solid var(--border); border-bottom: 0">
        <span style="color: var(--muted); font-size: 12.5px">{{ t('common.page') }} {{ page }} / {{ totalPages }}{{ t('common.pageSuffix') }}</span>
        <div style="margin-left: auto; display: flex; gap: 8px">
          <button class="btn btn-ghost btn-sm" :disabled="page <= 1" @click="changePage(page - 1)">{{ t('common.prev') }}</button>
          <button class="btn btn-ghost btn-sm" :disabled="page >= totalPages" @click="changePage(page + 1)">{{ t('common.next') }}</button>
        </div>
      </div>
    </div>

    <p v-if="!loading && !error && topic" class="chart-note" style="padding-top: 14px">
      {{ t('topic.growthNote') }}
      <RouterLink class="inline-link" to="/methodology#growth">{{ t('topic.growthLink') }}</RouterLink>
    </p>
  </div>
</template>
