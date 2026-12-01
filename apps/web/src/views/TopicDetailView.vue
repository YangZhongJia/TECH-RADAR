<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { ProjectCardData, Topic } from '@/types/api'
import DataState from '@/components/DataState.vue'
import ProjectCard from '@/components/ProjectCard.vue'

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
  { key: 'heat', label: '热度' },
  { key: 'growth_24h', label: '24h 增长' },
  { key: 'growth_7d', label: '7d 增长' },
  { key: 'stars', label: 'Star 总量' },
  { key: 'new', label: '最近发现' },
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
    error.value = err instanceof ApiError ? err.message : '加载主题项目失败'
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
        <RouterLink class="inline-link" to="/topics">主题索引</RouterLink>
        <h1 class="page-title" style="margin-top: 6px">{{ topic?.name_zh ?? key }}</h1>
        <p class="page-sub">
          <template v-if="topic">{{ topic.description }} · 共 {{ total }} 个已发布项目 · </template>
          主题标签由关键词规则推导，只用于检索分组，不代表质量或推荐排序
        </p>
      </div>
      <span class="chip">{{ key }}</span>
    </header>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState
      v-else-if="!topic"
      state="empty"
      :title="`主题「${key}」不存在`"
      message="该主题标签不在当前主题索引中。可返回主题索引选择有效主题，或等待采集任务生成新标签。"
    />
    <div v-else class="panel">
      <div class="toolbar">
        <div class="tabs" role="group" aria-label="排序">
          <button
            v-for="item in sorts"
            :key="item.key"
            class="tab"
            :class="{ active: sort === item.key }"
            @click="selectSort(item.key)"
          >
            {{ item.label }}
          </button>
        </div>
        <span class="metric-window" style="margin-left: auto">{{ total }} 个项目 · 第 {{ page }} / {{ totalPages }} 页</span>
      </div>

      <div class="panel-body">
        <DataState
          v-if="!projects.length"
          state="empty"
          title="该主题下暂无已发布项目"
          message="项目在采集、规则归一化并通过内容审核后才会出现在主题下。"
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
        <span style="color: var(--muted); font-size: 12.5px">第 {{ page }} / {{ totalPages }} 页</span>
        <div style="margin-left: auto; display: flex; gap: 8px">
          <button class="btn btn-ghost btn-sm" :disabled="page <= 1" @click="changePage(page - 1)">上一页</button>
          <button class="btn btn-ghost btn-sm" :disabled="page >= totalPages" @click="changePage(page + 1)">下一页</button>
        </div>
      </div>
    </div>

    <p v-if="!loading && !error && topic" class="chart-note" style="padding-top: 14px">
      排序口径：热度 = 24h Star 增量优先，其次 Star 总量；增长只使用本平台快照相减或来源自报增量，缺失时不补造数值。
      <RouterLink class="inline-link" to="/methodology#growth">增长口径</RouterLink>
    </p>
  </div>
</template>
