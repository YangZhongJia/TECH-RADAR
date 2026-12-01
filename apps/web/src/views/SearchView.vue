<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { SearchResults, Topic } from '@/types/api'
import DataState from '@/components/DataState.vue'
import TopicGrid from '@/components/TopicGrid.vue'
import SourceAvatar from '@/components/SourceAvatar.vue'
import { categoryName, formatCompact, relativeTime } from '@/utils/format'

interface ResultRow {
  title: string
  desc: string
  metric: string
  href: string
  avatar: string | null
}

interface ResultGroup {
  key: string
  title: string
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
      title: '项目',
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
      title: '情报',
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
      title: 'Agent',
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
      title: '模型',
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
    // 输入不足 2 个字符时会从地址栏移除 q，不能让这次移除清掉正在输入的文本。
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
    error.value = err instanceof ApiError ? err.message : '搜索失败'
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
    topicsError.value = err instanceof ApiError ? err.message : '加载热门主题失败'
  }
})
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">全站搜索</h1>
        <p class="page-sub">同时检索已发布项目、情报、AI Agent 与模型；结果按来源相关度排列，每行可追溯到原始条目。</p>
      </div>
    </header>

    <div class="panel" style="margin-bottom: var(--gap)">
      <div class="panel-body">
        <input
          v-model="term"
          class="input"
          type="search"
          placeholder="输入至少 2 个字符，搜索项目、情报、Agent 或模型"
          aria-label="全站搜索关键词"
          style="width: 100%"
        />
        <p class="chart-note" style="padding-top: 8px">
          输入后 300 毫秒自动检索；关键词同步到地址栏，可直接分享或刷新。少于 2 个字符不会发起请求。
        </p>
      </div>
    </div>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <template v-else-if="query.length >= 2">
      <DataState
        v-if="results && !resultCount"
        state="empty"
        :title="`未找到与「${query}」相关的内容`"
        message="搜索只覆盖已发布且通过审核的项目、情报、Agent 与模型；可尝试更短的关键词或浏览主题索引。"
      />
      <template v-else-if="results">
        <section v-for="group in groups" :key="group.key" class="panel" style="margin-bottom: var(--gap)">
          <div class="panel-head">
            <h2 class="panel-title">{{ group.title }}</h2>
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
          共 {{ resultCount }} 条结果。「项目」仅表示仓库关注度，「Agent」为社区关注榜，「模型」为观察指数，均不代表能力评测。
        </p>
      </template>
    </template>
    <template v-else>
      <section class="panel">
        <div class="panel-head">
          <h2 class="panel-title">热门主题</h2>
          <RouterLink class="panel-more" to="/topics">全部主题</RouterLink>
        </div>
        <div class="panel-body">
          <p class="chart-note" style="padding-bottom: 12px">
            {{ query.length ? '至少输入 2 个字符才会检索。' : '尚未输入关键词。' }}可以先从按项目数排序的热门主题进入：
          </p>
          <DataState v-if="topicsError" state="error" :message="topicsError" />
          <DataState v-else-if="!hotTopics.length" state="empty" title="暂无主题" message="主题索引生成后会自动出现在这里。" />
          <TopicGrid v-else :topics="hotTopics" dense />
        </div>
      </section>
    </template>
  </div>
</template>
