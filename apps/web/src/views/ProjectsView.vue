<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRefreshOnVisible } from '@/composables/useRefreshOnVisible'
import { useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { Category, ProjectCardData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import ProjectCard from '@/components/ProjectCard.vue'
import { topicName } from '@/utils/topics'
import { localeSignal, t } from '@/utils/i18n'

const route = useRoute()
const router = useRouter()

const loading = ref(true)
const error = ref<string | null>(null)
const projects = ref<ProjectCardData[]>([])
const categories = ref<Category[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 24

const searchTerm = ref(String(route.query.q ?? ''))
const sort = computed(() => String(route.query.sort ?? 'heat'))
const topic = computed(() => String(route.query.topic ?? ''))
const category = computed(() => String(route.query.category ?? ''))
const language = computed(() => String(route.query.language ?? ''))

const sorts = [
  { key: 'heat', labelKey: 'projects.sortHeat' },
  { key: 'growth_24h', labelKey: 'projects.sortGrowth24' },
  { key: 'growth_7d', labelKey: 'projects.sortGrowth7' },
  { key: 'growth_30d', labelKey: 'projects.sortGrowth30' },
  { key: 'stars', labelKey: 'projects.sortStars' },
  { key: 'new', labelKey: 'projects.sortNew' },
  { key: 'updated', labelKey: 'projects.sortUpdated' },
]

// Category rows carry both names; pick the one the reader asked for.
function catName(row: { name_zh: string; name_en?: string }): string {
  return localeSignal.value === 'zh-CN' || localeSignal.value === 'zh-TW'
    ? row.name_zh
    : row.name_en || row.name_zh
}

const topicOptions = ref<{ key: string; name_zh: string; name_en?: string }[]>([])

const languageOptions = ref<{ key: string; name: string; count: number }[]>([])

const categoriesWithProjects = computed(() => categories.value.filter((c) => c.count > 0))

function updateQuery(patch: Record<string, string | null>) {
  const query = { ...route.query }
  for (const [key, value] of Object.entries(patch)) {
    if (value === null || value === '') delete query[key]
    else query[key] = value
  }
  router.replace({ query })
}

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await api.projects({
      q: route.query.q ? String(route.query.q) : undefined,
      category: category.value || undefined,
      language: language.value || undefined,
      topic: topic.value || undefined,
      sort: sort.value,
      page: page.value,
      page_size: pageSize,
    })
    projects.value = res.data
    total.value = res.meta.total ?? res.data.length
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('projects.loadFailed')
  } finally {
    loading.value = false
  }
}

let debounce: ReturnType<typeof setTimeout> | undefined
watch(searchTerm, (value) => {
  clearTimeout(debounce)
  debounce = setTimeout(() => {
    page.value = 1
    updateQuery({ q: value.trim() || null })
  }, 300)
})

watch(
  () => [route.query.q, route.query.category, route.query.language, route.query.sort, route.query.topic],
  () => {
    page.value = 1
    load()
  },
)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))

useRefreshOnVisible(load)

onMounted(async () => {
  await load()
  try {
    const res = await api.categories()
    categories.value = res.data
  } catch {
    categories.value = []
  }
  try {
    const res = await api.topics()
    topicOptions.value = res.data
  } catch {
    topicOptions.value = []
  }
  try {
    const res = await api.languages()
    languageOptions.value = res.data
  } catch {
    languageOptions.value = []
  }
})

function changePage(next: number) {
  page.value = Math.min(Math.max(1, next), totalPages.value)
  load()
}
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
      <div>
        <h1 class="page-title">{{ t('projects.title') }}</h1>
        <p class="page-sub">
          {{ t('projects.countPrefix') }} {{ total }} {{ t('projects.countSuffix') }}
          <template v-if="topic">
            · {{ t('projects.currentTopic') }}<RouterLink class="inline-link" :to="`/topics/${topic}`">{{ topicName(topic) }}</RouterLink>
            <button type="button" class="chip" style="margin-left: 6px" @click="updateQuery({ topic: null })">{{ t('projects.clear') }}</button>
          </template>
        </p>
      </div>
      <RouterLink class="btn btn-ghost btn-sm" to="/rankings">{{ t('common.viewRankings') }}</RouterLink>
    </header>

    <div class="panel">
      <div class="toolbar">
        <input v-model="searchTerm" class="input" type="search" :placeholder="t('projects.searchPlaceholder')" style="flex: 1; min-width: 180px" />
        <select class="select" :value="category" :aria-label="t('projects.categoryFilter')" @change="updateQuery({ category: ($event.target as HTMLSelectElement).value || null })">
          <option value="">{{ t('common.allCategories') }}</option>
          <option v-for="c in categoriesWithProjects" :key="c.key" :value="c.key">{{ catName(c) }}（{{ c.count }}）</option>
        </select>
        <select class="select" :value="language" :aria-label="t('projects.languageFilter')" @change="updateQuery({ language: ($event.target as HTMLSelectElement).value || null })">
          <option value="">{{ t('common.allLanguages') }}</option>
          <option v-for="l in languageOptions" :key="l.key" :value="l.key">{{ l.name }}（{{ l.count }}）</option>
        </select>
        <select class="select" :value="topic" :aria-label="t('projects.topicFilter')" @change="updateQuery({ topic: ($event.target as HTMLSelectElement).value || null })">
          <option value="">{{ t('common.allTopics') }}</option>
          <option v-for="t in topicOptions" :key="t.key" :value="t.key">{{ catName(t) }}</option>
        </select>
        <div class="tabs" style="margin-left: auto" role="group" :aria-label="t('common.sort')">
          <button
            v-for="item in sorts"
            :key="item.key"
            class="tab"
            :class="{ active: sort === item.key }"
            @click="updateQuery({ sort: item.key })"
          >
            {{ t(item.labelKey) }}
          </button>
        </div>
      </div>

      <div class="panel-body">
        <DataState v-if="loading" state="loading" />
        <DataState v-else-if="error" state="error" :message="error" />
        <DataState
          v-else-if="!projects.length"
          state="empty"
          :title="t('projects.emptyTitle')"
          :message="t('projects.emptyMessage')"
        />
        <div v-else class="card-grid">
          <ProjectCard
            v-for="project in projects"
            :key="project.slug"
            :project="project"
            :badge-key="topic || undefined"
            @compare="addToCompare"
          />
        </div>
      </div>

      <div v-if="!loading && !error && total > pageSize" class="toolbar" style="border-top: 1px solid var(--border); border-bottom: 0">
        <span style="color: var(--muted); font-size: 12.5px">{{ t('common.page') }} {{ page }} / {{ totalPages }}{{ t('common.pageSuffix') }}</span>
        <div style="margin-left: auto; display: flex; gap: 8px">
          <button class="btn btn-ghost btn-sm" :disabled="page <= 1" @click="changePage(page - 1)">{{ t('common.prev') }}</button>
          <button class="btn btn-ghost btn-sm" :disabled="page >= totalPages" @click="changePage(page + 1)">{{ t('common.next') }}</button>
        </div>
      </div>
    </div>

    <p class="chart-note" style="padding-top: 14px">
      {{ t('projects.sortNote') }}
    </p>
  </div>
</template>
