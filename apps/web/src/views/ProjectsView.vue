<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { Category, ProjectCardData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import ProjectCard from '@/components/ProjectCard.vue'
import { topicName } from '@/utils/topics'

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
  { key: 'heat', label: '热度' },
  { key: 'growth_24h', label: '24h 增长' },
  { key: 'growth_7d', label: '7d 增长' },
  { key: 'growth_30d', label: '30d 增长' },
  { key: 'stars', label: 'Star 总量' },
  { key: 'new', label: '最近发现' },
  { key: 'updated', label: '最近更新' },
]

const topicOptions = ref<{ key: string; name_zh: string }[]>([])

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
    error.value = err instanceof ApiError ? err.message : '加载项目列表失败'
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
        <h1 class="page-title">GitHub 项目库</h1>
        <p class="page-sub">
          共 {{ total }} 个已发布项目 · 指标来自 GitHub 公开接口与本平台快照，Star 不代表项目质量
          <template v-if="topic">
            · 当前主题：<RouterLink class="inline-link" :to="`/topics/${topic}`">{{ topicName(topic) }}</RouterLink>
            <button type="button" class="chip" style="margin-left: 6px" @click="updateQuery({ topic: null })">清除</button>
          </template>
        </p>
      </div>
      <RouterLink class="btn btn-ghost btn-sm" to="/rankings">查看排行榜</RouterLink>
    </header>

    <div class="panel">
      <div class="toolbar">
        <input v-model="searchTerm" class="input" type="search" placeholder="搜索名称、描述或标签" style="flex: 1; min-width: 180px" />
        <select class="select" :value="category" aria-label="分类筛选" @change="updateQuery({ category: ($event.target as HTMLSelectElement).value || null })">
          <option value="">全部分类</option>
          <option v-for="c in categoriesWithProjects" :key="c.key" :value="c.key">{{ c.name_zh }}（{{ c.count }}）</option>
        </select>
        <select class="select" :value="language" aria-label="语言筛选" @change="updateQuery({ language: ($event.target as HTMLSelectElement).value || null })">
          <option value="">全部语言</option>
          <option v-for="l in languageOptions" :key="l.key" :value="l.key">{{ l.name }}（{{ l.count }}）</option>
        </select>
        <select class="select" :value="topic" aria-label="主题筛选" @change="updateQuery({ topic: ($event.target as HTMLSelectElement).value || null })">
          <option value="">全部主题</option>
          <option v-for="t in topicOptions" :key="t.key" :value="t.key">{{ t.name_zh }}</option>
        </select>
        <div class="tabs" style="margin-left: auto" role="group" aria-label="排序">
          <button
            v-for="item in sorts"
            :key="item.key"
            class="tab"
            :class="{ active: sort === item.key }"
            @click="updateQuery({ sort: item.key })"
          >
            {{ item.label }}
          </button>
        </div>
      </div>

      <div class="panel-body">
        <DataState v-if="loading" state="loading" />
        <DataState v-else-if="error" state="error" :message="error" />
        <DataState
          v-else-if="!projects.length"
          state="empty"
          title="没有符合条件的项目"
          message="调整搜索或筛选条件，或等待采集任务写入新数据。"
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
        <span style="color: var(--muted); font-size: 12.5px">第 {{ page }} / {{ totalPages }} 页</span>
        <div style="margin-left: auto; display: flex; gap: 8px">
          <button class="btn btn-ghost btn-sm" :disabled="page <= 1" @click="changePage(page - 1)">上一页</button>
          <button class="btn btn-ghost btn-sm" :disabled="page >= totalPages" @click="changePage(page + 1)">下一页</button>
        </div>
      </div>
    </div>

    <p class="chart-note" style="padding-top: 14px">
      排序口径：热度 = 24h Star 增量优先，其次 Star 总量；增长榜仅使用本平台快照差值或来源页面自报增量，缺失时不会补造数值。
    </p>
  </div>
</template>
