<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { DailyReportData, DailySummary, IntelligenceCardData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { categoryName, formatDate, formatNumber, relativeTime } from '@/utils/format'

const loading = ref(true)
const error = ref<string | null>(null)
const reports = ref<DailySummary[]>([])
const report = ref<DailyReportData | null>(null)

const itemTypeLabels: Record<string, string> = {
  project: '项目',
  discussion: '讨论',
  paper: '论文',
  model: '模型',
  agent: 'Agent',
  tool: '工具',
  release: '发布',
}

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
  const [listResult, latestResult] = await Promise.allSettled([api.dailyList(), api.dailyLatest()])

  if (listResult.status === 'rejected') {
    error.value = listResult.reason instanceof ApiError ? listResult.reason.message : '加载日报列表失败'
    loading.value = false
    return
  }
  reports.value = listResult.value.data

  if (latestResult.status === 'fulfilled') {
    report.value = latestResult.value.data
  } else if (latestResult.reason instanceof ApiError && latestResult.reason.status === 404) {
    report.value = null
  } else {
    error.value = latestResult.reason instanceof ApiError ? latestResult.reason.message : '加载最新日报失败'
    loading.value = false
    return
  }
  loading.value = false
}

onMounted(load)
</script>

<template>
  <div class="page">
    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />

    <template v-else>
      <header class="page-head">
        <div>
          <h1 class="page-title">每日情报</h1>
          <p class="page-sub">按北京时间自然日汇总的项目、讨论与论文，均标注来源与采集时间。</p>
        </div>
        <RouterLink v-if="report" class="btn btn-ghost btn-sm" :to="`/daily/${report.report_date}`">
          本期的固定链接
        </RouterLink>
      </header>

      <div class="grid grid-12">
        <aside class="col-4">
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title">已发布日报</h2>
              <span class="panel-more">{{ reports.length }} 期</span>
            </div>
            <DataState
              v-if="!reports.length"
              state="empty"
              title="暂无已发布日报"
              message="日报需经人工审核后才会公开，请稍后再来。"
            />
            <nav v-else aria-label="日报列表">
              <RouterLink
                v-for="entry in reports"
                :key="entry.report_date"
                :to="`/daily/${entry.report_date}`"
                class="rank-row"
                style="grid-template-columns: minmax(0, 1fr) auto"
              >
                <span class="rank-main">
                  <span class="rank-name" style="display: block">{{ formatDate(entry.report_date) }}</span>
                  <span class="rank-desc" style="display: block">{{ entry.title }}</span>
                </span>
                <span class="chip success">已发布</span>
              </RouterLink>
            </nav>
          </div>
        </aside>

        <main class="col-8">
          <DataState
            v-if="!report"
            state="empty"
            title="还没有已发布的日报"
            message="最新一期日报仍处于 AI 与人工审核流程中。审核通过后会出现在此处，本平台不会用占位内容代替真实报告。"
          />

          <template v-else>
            <div class="panel">
              <div class="panel-head">
                <h2 class="panel-title">{{ report.title }}</h2>
                <span class="panel-more">
                  {{ formatDate(report.report_date) }} · {{ relativeTime(report.published_at) }}
                </span>
              </div>
              <div class="panel-body">
                <p v-if="report.intro" class="prose" style="margin: 0 0 12px">{{ report.intro }}</p>
                <div class="detail-meta">
                  <span class="chip success">已发布</span>
                  <span v-if="report.stats.partial === true" class="chip warning">当日进行中</span>
                  <span class="chip">{{ report.timezone }}</span>
                  <span class="chip">生成于 {{ formatDate(report.generated_at, true) }}</span>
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
              自然日。当 stats.partial 为 true 时表示当日采集仍在进行，条目数会继续增长；平台不会预告最终数量。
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
                      <span class="chip accent">{{ categoryName(item.category) }}</span>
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
        </main>
      </div>
    </template>
  </div>
</template>
