<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { DailyReportData, DailySummary, IntelligenceCardData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { categoryName, formatDate, formatNumber, relativeTime } from '@/utils/format'

const route = useRoute()
const loading = ref(true)
const error = ref<string | null>(null)
const notFound = ref(false)
const report = ref<DailyReportData | null>(null)
const reports = ref<DailySummary[]>([])

const date = computed(() => String(route.params.date ?? ''))

const itemTypeLabels: Record<string, string> = {
  project: '项目',
  discussion: '讨论',
  paper: '论文',
  model: '模型',
  agent: 'Agent',
  tool: '工具',
  release: '发布',
}

const listIndex = computed(() => reports.value.findIndex((entry) => entry.report_date === date.value))
const newer = computed(() => (listIndex.value > 0 ? reports.value[listIndex.value - 1] : null))
const older = computed(() =>
  listIndex.value >= 0 && listIndex.value < reports.value.length - 1 ? reports.value[listIndex.value + 1] : null,
)

function itemLink(item: IntelligenceCardData): string {
  return item.entity_slug ? `/projects/${item.entity_slug}` : `/intelligence/${item.slug}`
}

function stat(key: string): number {
  const value = report.value?.stats[key]
  return typeof value === 'number' ? value : 0
}

async function load() {
  loading.value = true
  error.value = null
  notFound.value = false
  report.value = null

  const [listResult, reportResult] = await Promise.allSettled([api.dailyList(), api.daily(date.value)])

  if (listResult.status === 'fulfilled') {
    reports.value = listResult.value.data
  }

  if (reportResult.status === 'fulfilled') {
    report.value = reportResult.value.data
  } else if (reportResult.reason instanceof ApiError && reportResult.reason.status === 404) {
    notFound.value = true
  } else {
    error.value = reportResult.reason instanceof ApiError ? reportResult.reason.message : '加载日报失败'
  }
  loading.value = false
}

watch(() => route.params.date, load, { immediate: true })
</script>

<template>
  <div class="page">
    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />

    <template v-else>
      <header class="page-head">
        <div>
          <p class="page-sub">{{ formatDate(report?.report_date ?? date) }}</p>
          <h1 class="page-title">{{ report?.title ?? '每日情报' }}</h1>
        </div>
        <div style="display: flex; flex-wrap: wrap; gap: 8px">
          <RouterLink v-if="newer" class="btn btn-ghost btn-sm" :to="`/daily/${newer.report_date}`">
            ← 更新一期
          </RouterLink>
          <RouterLink v-if="older" class="btn btn-ghost btn-sm" :to="`/daily/${older.report_date}`">
            更早一期 →
          </RouterLink>
          <RouterLink class="btn btn-ghost btn-sm" to="/daily">返回日报列表</RouterLink>
        </div>
      </header>

      <DataState
        v-if="notFound || !report"
        state="empty"
        title="未找到该日报"
        :message="`${date} 没有已发布的日报。日报需经人工审核后才会公开，请从日报列表选择其他日期。`"
      />

      <template v-else>
        <div class="panel">
          <div class="panel-body">
            <p v-if="report.intro" class="prose" style="margin: 0 0 12px">{{ report.intro }}</p>
            <div class="detail-meta">
              <span class="chip success">已发布</span>
              <span v-if="report.stats.partial === true" class="chip warning">当日进行中</span>
              <span class="chip">{{ report.timezone }}</span>
              <span class="chip">发布 {{ formatDate(report.published_at, true) }}</span>
              <span class="chip">生成 {{ formatDate(report.generated_at, true) }}</span>
            </div>
          </div>
        </div>

        <section class="metric-strip" aria-label="日报统计">
          <article class="metric">
            <div style="min-width: 0">
              <div class="metric-value">{{ formatNumber(stat('items')) }}</div>
              <div class="metric-label">条目</div>
              <div class="metric-window">本期全部情报</div>
            </div>
          </article>
          <article class="metric">
            <div style="min-width: 0">
              <div class="metric-value">{{ formatNumber(stat('projects')) }}</div>
              <div class="metric-label">项目</div>
              <div class="metric-window">GitHub 仓库</div>
            </div>
          </article>
          <article class="metric">
            <div style="min-width: 0">
              <div class="metric-value">{{ formatNumber(stat('discussions')) }}</div>
              <div class="metric-label">讨论</div>
              <div class="metric-window">社区与技术讨论</div>
            </div>
          </article>
          <article class="metric">
            <div style="min-width: 0">
              <div class="metric-value">{{ formatNumber(stat('papers')) }}</div>
              <div class="metric-label">论文</div>
              <div class="metric-window">arXiv 新提交</div>
            </div>
          </article>
          <article class="metric">
            <div style="min-width: 0">
              <div class="metric-value">{{ report.stats.partial === true ? '进行中' : '已完结' }}</div>
              <div class="metric-label">当日状态</div>
              <div class="metric-window">{{ report.timezone }}</div>
            </div>
          </article>
        </section>

        <p class="chart-note" style="padding: 10px 0 0">
          统计窗口为
          <span style="color: var(--fg)">{{ report.timezone }} 00:00–24:00</span>
          自然日。当 stats.partial 为 true 时表示当日采集仍在进行，条目数会继续增长。
        </p>

        <DataState
          v-if="!report.sections.length"
          state="empty"
          title="本期暂无条目"
          message="该日报已发布，但审核通过的情报条目为空。"
        />

        <section
          v-for="section in report.sections"
          :key="section.section_key"
          class="panel"
          style="margin-top: var(--gap)"
        >
          <div class="panel-head">
            <h2 class="panel-title">{{ section.title }}</h2>
            <span class="panel-more">{{ section.items.length }} 条</span>
          </div>
          <div class="panel-body">
            <div class="card-grid">
              <RouterLink
                v-for="item in section.items"
                :key="item.slug"
                :to="itemLink(item)"
                class="project-card"
              >
                <div class="project-card-head">
                  <!-- Discussions/papers carry a coarse classifier category; the type chip is the honest label. -->
                  <span v-if="item.item_type !== 'discussion' && item.item_type !== 'paper'" class="chip accent">{{ categoryName(item.category) }}</span>
                  <span class="chip">{{ itemTypeLabels[item.item_type] ?? item.item_type }}</span>
                  <span v-if="item.ai_generated" class="chip warning" style="margin-left: auto">AI 整理</span>
                </div>
                <div class="project-card-title">{{ item.title }}</div>
                <p class="project-card-desc">{{ item.summary }}</p>
                <div class="project-card-foot">
                  <span>{{ relativeTime(item.published_at || item.source_published_at || item.collected_at) }}</span>
                  <span v-if="item.entity_slug" style="margin-left: auto">关联项目 →</span>
                </div>
              </RouterLink>
            </div>
          </div>
        </section>
      </template>
    </template>
  </div>
</template>
