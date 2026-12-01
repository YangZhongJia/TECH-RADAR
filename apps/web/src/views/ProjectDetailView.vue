<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import type { EChartsCoreOption } from 'echarts/core'
import { api, ApiError } from '@/api/client'
import type { MetricSeries, ProjectCardData, ProjectDetailData, Topic } from '@/types/api'
import BaseChart from '@/components/BaseChart.vue'
import DataState from '@/components/DataState.vue'
import SourceAvatar from '@/components/SourceAvatar.vue'
import { chartPalette, themeSignal } from '@/utils/theme'
import {
  categoryName,
  formatCompact,
  formatDate,
  formatNumber,
  recommendationLabels,
  relativeTime,
} from '@/utils/format'

const route = useRoute()
const loading = ref(true)
const error = ref<string | null>(null)
const project = ref<ProjectDetailData | null>(null)
const range = ref<'7d' | '30d' | '90d'>('30d')
const series = ref<MetricSeries | null>(null)
const seriesError = ref<string | null>(null)
const tab = ref<'overview' | 'analysis' | 'releases'>('overview')
const topics = ref<Topic[]>([])
const related = ref<ProjectCardData[]>([])

const PLACEHOLDER = '公开信息未提供，需查看仓库文档确认。'

const detailTabs = [
  { key: 'overview' as const, label: '概览' },
  { key: 'analysis' as const, label: '分析' },
  { key: 'releases' as const, label: '发布记录' },
]

const chartOption = computed<EChartsCoreOption>(() => {
  const points = series.value?.points ?? []
  const palette = chartPalette(themeSignal.value)
  return {
    backgroundColor: 'transparent',
    grid: { left: 44, right: 16, top: 30, bottom: 26 },
    tooltip: {
      trigger: 'axis',
      backgroundColor: palette.tooltipBg,
      borderColor: palette.tooltipBorder,
      textStyle: { color: palette.text },
      valueFormatter: (value: unknown) => formatNumber(Number(value)),
    },
    legend: { top: 0, right: 0, icon: 'circle', itemWidth: 8, itemHeight: 8, textStyle: { color: palette.muted, fontSize: 11 } },
    xAxis: {
      type: 'category',
      data: points.map((p) => formatDate(p.observed_at)),
      boundaryGap: false,
      axisLine: { lineStyle: { color: palette.rule } },
      axisLabel: { color: palette.muted, fontSize: 10.5 },
    },
    yAxis: {
      type: 'value',
      scale: true,
      splitLine: { lineStyle: { color: palette.rule, type: 'dashed' } },
      axisLabel: { color: palette.muted, fontSize: 10.5, formatter: (v: number) => formatCompact(v) },
    },
    series: [
      {
        name: 'Star',
        type: 'line',
        smooth: false,
        symbol: 'circle',
        symbolSize: 4,
        data: points.map((p) => p.stars),
        lineStyle: { width: 2, color: '#3b82f6' },
        itemStyle: { color: '#3b82f6' },
        areaStyle: { opacity: 0.1, color: '#3b82f6' },
      },
      {
        name: 'Fork',
        type: 'line',
        smooth: false,
        symbol: 'circle',
        symbolSize: 3,
        data: points.map((p) => p.forks),
        lineStyle: { width: 1.6, color: '#a78bfa' },
        itemStyle: { color: '#a78bfa' },
      },
    ],
  }
})

const analysis = computed(() => project.value?.analysis ?? null)
const currentTopicKey = computed(() => project.value?.site_topics?.[0] ?? null)

const topicMap = computed(() => new Map(topics.value.map((topic) => [topic.key, topic])))

function topicLabel(key: string): string {
  return topicMap.value.get(key)?.name_zh ?? key
}

const positioningText = computed(() => {
  const current = project.value
  if (!current) return null
  // Prefer the functional summary; fall back to the source one-liner when the
  // analysis is missing entirely.
  return (
    analysis.value?.summary ||
    current.one_liner_zh ||
    current.description_original ||
    current.description_zh ||
    null
  )
})

// The audience list is never empty: LLM output when available, otherwise the
// category/topic inference, otherwise the project's own declared purpose.
const audienceIsInferred = computed(() => {
  const fromAnalysis = analysis.value?.target_users ?? []
  return fromAnalysis.length === 0 || analysis.value?.model_provider === 'rule'
})

const targetUsers = computed(() => {
  const fromAnalysis = analysis.value?.target_users ?? []
  if (fromAnalysis.length) return fromAnalysis
  const current = project.value
  if (!current) return []
  const out: string[] = []
  const topicLabel = (key: string) => topicMap.value.get(key)?.name_zh ?? key
  for (const key of current.site_topics ?? []) {
    out.push(`关注「${topicLabel(key)}」方向的开发者`)
  }
  if (current.primary_language) out.push(`${current.primary_language} 技术栈的开发者`)
  if (current.category_key) out.push(`需要${categoryName(current.category_key)}方案的团队`)
  return out.slice(0, 4)
})

const scenarioList = computed(() =>
  (project.value?.site_topics ?? []).map((key) => {
    const info = topicMap.value.get(key)
    return { key, label: info?.name_zh ?? key, desc: info?.description ?? null }
  }),
)

const deployNote = computed(() => {
  const current = project.value
  if (!current) return null
  const hasLicense = Boolean(current.license_spdx)
  const hasReleases = current.releases.length > 0
  if (!hasLicense && !hasReleases && !current.primary_language) return null
  const facts: string[] = []
  if (current.primary_language) facts.push(`主要语言 ${current.primary_language}`)
  facts.push(hasLicense ? `许可证 ${current.license_spdx}` : '未标注开源许可证')
  if (hasReleases) facts.push(`仓库提供 ${current.releases.length} 条发布记录`)
  const docs = hasReleases ? '仓库 README 与发布说明' : '仓库 README 与构建脚本'
  return `${facts.join('，')}。可参照${docs}自行部署，本平台未实测部署流程。`
})

const coreFeatures = computed(() => analysis.value?.key_features ?? [])

const limitsAndRisks = computed(() => {
  const seen = new Set<string>()
  const merged: string[] = []
  for (const raw of [...(analysis.value?.limitations ?? []), ...(project.value?.risks ?? [])]) {
    const text = raw.trim()
    if (!text || seen.has(text)) continue
    seen.add(text)
    merged.push(text)
  }
  return merged
})

// Every project shows a real check list: each row is computed from a source
// field, so the panel is never a placeholder even when no problem was found.
const riskChecks = computed(() => {
  const current = project.value
  if (!current) return []
  const checks: { label: string; ok: boolean; detail: string }[] = []
  checks.push({
    label: '维护状态',
    ok: !current.archived && (!current.pushed_at || Date.now() - new Date(current.pushed_at).getTime() < 180 * 864e5),
    detail: current.archived
      ? '仓库已归档，可能停止维护'
      : current.pushed_at
        ? `最近推送 ${formatDate(current.pushed_at)}`
        : '来源未提供最近推送时间',
  })
  checks.push({
    label: '开源许可证',
    ok: Boolean(current.license_spdx) && !['NOASSERTION', 'OTHER'].includes(current.license_spdx as string),
    detail: current.license_spdx && !['NOASSERTION', 'OTHER'].includes(current.license_spdx)
      ? `${current.license_spdx}，商用前请以仓库 LICENSE 为准`
      : '未标注或未标准化，复用代码前需确认授权',
  })
  checks.push({
    label: '历史快照',
    ok: (current.snapshot_count ?? 0) >= 2,
    detail: (current.snapshot_count ?? 0) >= 2
      ? `${current.snapshot_count} 个快照，增长趋势可计算`
      : '快照不足 2 个，增长趋势暂不可用',
  })
  checks.push({
    label: '质量验证',
    ok: false,
    detail: '本平台未做可复现实测，能力与质量以仓库文档和社区反馈为准',
  })
  return checks
})

const compareRepos = computed(() => {
  const slug = project.value?.slug
  if (!slug) return ''
  return [slug, ...related.value.slice(0, 3).map((item) => item.slug)].join(',')
})

async function loadTopics() {
  try {
    const res = await api.topics()
    topics.value = res.data
  } catch {
    topics.value = []
  }
}

async function loadRelated(slug: string, topic: string | null) {
  related.value = []
  const pick = (items: ProjectCardData[]) => items.filter((item) => item.slug !== slug).slice(0, 3)
  // Topic first, then the same category, then the overall hot list: the panel
  // must never be empty just because a niche topic has a single member.
  const attempts: Record<string, string | undefined>[] = []
  if (topic) attempts.push({ topic })
  if (project.value?.category_key) attempts.push({ category: project.value.category_key })
  attempts.push({})
  for (const filter of attempts) {
    try {
      const res = await api.projects({ ...filter, sort: 'heat', page_size: 5 })
      const picked = pick(res.data)
      if (picked.length) {
        related.value = picked
        return
      }
    } catch {
      // try the next, broader filter
    }
  }
}

async function loadSeries() {
  if (!project.value) return
  seriesError.value = null
  try {
    const res = await api.projectMetrics(project.value.slug, range.value)
    series.value = res.data
  } catch (err) {
    series.value = null
    seriesError.value = err instanceof ApiError ? err.message : '趋势数据加载失败'
  }
}

async function load() {
  loading.value = true
  error.value = null
  project.value = null
  related.value = []
  try {
    const res = await api.project(route.params.slug as string)
    project.value = res.data
    await Promise.all([loadSeries(), loadRelated(res.data.slug, res.data.site_topics?.[0] ?? null)])
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载项目详情失败'
  } finally {
    loading.value = false
  }
}

watch(
  () => route.params.slug,
  () => load(),
)

watch(range, loadSeries)

onMounted(() => {
  loadTopics()
  load()
})
</script>

<template>
  <div class="page">
    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" title="项目不存在或尚未发布" />
    <template v-else-if="project">
      <nav style="font-size: 12px; color: var(--muted-dim); margin-bottom: 14px">
        <RouterLink to="/projects" style="color: var(--muted)">GitHub 项目</RouterLink>
        <span> / </span>
        <span>{{ project.full_name }}</span>
      </nav>

      <section class="detail-hero">
        <div class="panel detail-hero-main">
          <div style="display: flex; gap: 16px; align-items: stretch; flex: 1">
            <SourceAvatar :src="project.avatar_url" :name="project.name" :size="56" />
            <div style="min-width: 0; flex: 1; display: flex; flex-direction: column">
              <h1 class="detail-title">{{ project.name }}</h1>
              <p style="color: var(--muted); font-size: 13px; margin-top: 2px">{{ project.owner }} · {{ project.full_name }}</p>
              <div class="detail-meta">
                <span class="chip accent">{{ categoryName(project.category_key) }}</span>
                <span v-if="project.primary_language" class="chip">{{ project.primary_language }}</span>
                <span v-if="project.license_spdx" class="chip">{{ project.license_spdx }}</span>
                <span v-if="project.archived" class="chip danger">已归档</span>
                <span v-if="project.analysis?.recommendation_label" class="chip success">
                  {{ recommendationLabels[project.analysis.recommendation_label] ?? project.analysis.recommendation_label }}
                </span>
              </div>
              <p style="margin-top: 12px; color: var(--fg); font-size: 14px; line-height: 1.65">
                {{ project.one_liner_zh || project.description_original || project.description_zh || '来源未提供项目简介' }}
              </p>
              <div style="display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px">
                <a class="btn btn-primary btn-sm" :href="project.repository_url" target="_blank" rel="noopener noreferrer">访问仓库 ↗</a>
                <a v-if="project.homepage_url" class="btn btn-ghost btn-sm" :href="project.homepage_url" target="_blank" rel="noopener noreferrer">官网 ↗</a>
              </div>
              <p style="margin-top: auto; padding-top: 16px; font-size: 11.5px; color: var(--muted-dim); line-height: 1.7">
                收录依据：GitHub 公开接口与仓库元数据，经自动采集、人工审核后发布。指标为采集时点快照，与来源页面当前值可能不同。
              </p>
            </div>
          </div>
        </div>

        <div class="panel" style="padding: 18px; display: grid; gap: 14px">
          <div class="kv">
            <dt>Star</dt>
            <dd class="rank-metric" style="text-align: left">{{ formatNumber(project.stars) }}</dd>
            <dt>24h 增量</dt>
            <dd class="rank-metric" style="text-align: left; color: var(--success)">{{ project.stars_delta_24h > 0 ? `+${formatNumber(project.stars_delta_24h)}` : '—' }}</dd>
            <dt>7d 增量</dt>
            <dd class="rank-metric" style="text-align: left">{{ project.stars_delta_7d > 0 ? `+${formatNumber(project.stars_delta_7d)}` : '—' }}</dd>
            <dt>Fork</dt>
            <dd class="rank-metric" style="text-align: left">{{ formatNumber(project.forks) }}</dd>
            <dt>Open Issues</dt>
            <dd class="rank-metric" style="text-align: left">{{ formatNumber(project.open_issues) }}</dd>
            <dt>快照数</dt>
            <dd>{{ project.snapshot_count }}</dd>
            <dt>最近推送</dt>
            <dd>{{ formatDate(project.pushed_at) }}</dd>
            <dt>采集时间</dt>
            <dd>{{ formatDate(project.last_seen_at, true) }}</dd>
          </div>
          <p style="font-size: 11.5px; color: var(--muted-dim); border-top: 1px solid var(--border); padding-top: 10px">
            数据来源：GitHub 公开接口；时间均为 UTC 存储、北京时间展示。
          </p>
        </div>
      </section>

      <div class="tabs detail-tabs" role="tablist" aria-label="详情分区">
        <button
          v-for="item in detailTabs"
          :key="item.key"
          class="tab"
          :class="{ active: tab === item.key }"
          role="tab"
          :aria-selected="tab === item.key"
          @click="tab = item.key"
        >
          {{ item.label }}
        </button>
      </div>

      <section v-if="tab === 'overview'" class="detail-masonry">
        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">项目定位</h2></div>
          <div class="panel-body prose">
            <p v-if="positioningText">{{ positioningText }}</p>
            <p v-else style="color: var(--muted-dim)">{{ PLACEHOLDER }}</p>
          </div>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head">
            <h2 class="panel-title">适合谁</h2>
            <span v-if="audienceIsInferred" class="chip" style="margin-left: auto">按分类推断</span>
          </div>
          <div class="panel-body">
            <ul class="prose" style="margin: 0; padding-left: 18px; display: grid; gap: 6px">
              <li v-for="user in targetUsers" :key="user">{{ user }}</li>
            </ul>
            <p v-if="audienceIsInferred" class="chart-note" style="padding: 10px 0 0">
              以上人群由项目分类与主题标签推断，来源未直接声明；仅供筛选参考，不代表适用性已验证。
            </p>
          </div>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">核心功能</h2></div>
          <div class="panel-body">
            <ul v-if="coreFeatures.length" class="prose" style="margin: 0; padding-left: 18px; display: grid; gap: 6px">
              <li v-for="feature in coreFeatures" :key="feature">{{ feature }}</li>
            </ul>
            <p v-else style="font-size: 12.5px; color: var(--muted-dim); margin: 0">{{ PLACEHOLDER }}</p>
          </div>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">典型场景</h2></div>
          <div class="panel-body">
            <template v-if="scenarioList.length">
              <div v-for="scenario in scenarioList" :key="scenario.key" class="evidence" style="border-left-color: var(--border)">
                <RouterLink :to="`/topics/${scenario.key}`" class="inline-link" style="color: var(--fg)">{{ scenario.label }}</RouterLink>
                <div style="font-size: 11.5px; color: var(--muted-dim)">{{ scenario.desc || '该主题暂无补充说明。' }}</div>
              </div>
            </template>
            <p v-else style="font-size: 12.5px; color: var(--muted-dim); margin: 0">{{ PLACEHOLDER }}</p>
          </div>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">限制与注意点</h2></div>
          <div class="panel-body">
            <ul v-if="limitsAndRisks.length" class="prose" style="margin: 0; padding-left: 18px; display: grid; gap: 6px">
              <li v-for="item in limitsAndRisks" :key="item">{{ item }}</li>
            </ul>
            <p v-else style="font-size: 12.5px; color: var(--muted-dim); margin: 0">未记录已知限制或风险提示。</p>
          </div>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">部署难度</h2></div>
          <div class="panel-body">
            <p v-if="deployNote" style="font-size: 12.5px; color: var(--muted); margin: 0; line-height: 1.7">{{ deployNote }}</p>
            <p v-else style="font-size: 12.5px; color: var(--muted-dim); margin: 0">{{ PLACEHOLDER }}</p>
          </div>
        </div>

        <div class="panel masonry-item span-2">
          <div class="panel-head">
            <h2 class="panel-title">Star / Fork 历史</h2>
            <div class="tabs" style="margin-left: auto">
              <button v-for="r in (['7d', '30d', '90d'] as const)" :key="r" class="tab" :class="{ active: range === r }" @click="range = r">{{ r }}</button>
            </div>
          </div>
          <BaseChart v-if="series && series.points.length" :option="chartOption" height="280px" label="项目 Star 与 Fork 历史快照折线图" />
          <DataState v-else state="empty" title="暂无足够快照" :message="series?.missing_note || seriesError || '本平台不补造历史曲线，等待更多快照写入。'" />
          <p class="chart-note">{{ series?.missing_note || '曲线点均为本平台真实快照，未做平滑或插值。' }}</p>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">数据快照</h2></div>
          <div class="panel-body">
            <div class="kv kv-wide">
              <dt>Star</dt>
              <dd class="rank-metric" style="text-align: left">{{ formatNumber(project.stars) }}</dd>
              <dt>Fork</dt>
              <dd class="rank-metric" style="text-align: left">{{ formatNumber(project.forks) }}</dd>
              <dt>Issues</dt>
              <dd>{{ formatNumber(project.open_issues) }}</dd>
              <dt>语言</dt>
              <dd>{{ project.primary_language || '未标注' }}</dd>
              <dt>许可证</dt>
              <dd>{{ project.license_spdx || '未标注' }}</dd>
              <dt>最近 Push</dt>
              <dd>{{ formatDate(project.pushed_at) }}</dd>
              <dt>首次收录</dt>
              <dd>{{ formatDate(project.first_seen_at) }}</dd>
              <dt>快照数量</dt>
              <dd>{{ project.snapshot_count }}</dd>
              <dt>采集时间</dt>
              <dd>{{ formatDate(project.last_seen_at, true) }}</dd>
              <template v-if="project.stars_delta_30d > 0">
                <dt>30d 增量</dt>
                <dd style="color: var(--success)">+{{ formatNumber(project.stars_delta_30d) }}</dd>
              </template>
            </div>
          </div>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">风险提示</h2></div>
          <div class="panel-body">
            <ul style="margin: 0; padding: 0; list-style: none; display: grid; gap: 7px; font-size: 12.5px">
              <li v-for="check in riskChecks" :key="check.label" style="display: flex; gap: 8px; align-items: flex-start">
                <span aria-hidden="true" :style="{ color: check.ok ? 'var(--success)' : 'var(--warning)' }">{{ check.ok ? '✓' : '!' }}</span>
                <span>
                  <span style="color: var(--fg)">{{ check.label }}</span>
                  <span style="color: var(--muted)"> — {{ check.detail }}</span>
                </span>
              </li>
            </ul>
          </div>
        </div>

        <div class="panel masonry-item span-2">
          <div class="panel-head"><h2 class="panel-title">来源</h2></div>
          <div class="panel-body" style="display: flex; flex-wrap: wrap; gap: 14px; align-items: baseline">
            <div v-for="ref in project.evidence" :key="ref.url" class="evidence" style="margin: 0">
              <a :href="ref.url" target="_blank" rel="noopener noreferrer">{{ ref.name }} ↗</a>
              <span style="font-size: 11px; color: var(--muted-dim)">采集于 {{ formatDate(ref.observed_at, true) }}</span>
            </div>
            <span style="font-size: 11.5px; color: var(--muted-dim)">
              首次发现：{{ formatDate(project.first_seen_at) }} · 最近采集：{{ relativeTime(project.last_seen_at) }}
            </span>
          </div>
        </div>
      </section>
      <section v-else-if="tab === 'analysis'" class="grid grid-12 detail-grid">
        <div class="col-8">
          <div v-if="project.analysis" class="panel">
            <div class="panel-head">
              <h2 class="panel-title">中文分析</h2>
              <span class="chip" :class="project.analysis.ai_generated ? 'accent' : ''" style="margin-left: auto">
                {{ project.analysis.ai_generated ? 'AI 整理 · 已人工审核' : '规则引擎整理 · 已人工审核' }}
              </span>
            </div>
            <div class="panel-body prose">
              <p>{{ project.analysis.summary }}</p>
              <template v-if="project.analysis.problem_solved">
                <h2>解决的问题</h2>
                <p>{{ project.analysis.problem_solved }}</p>
              </template>
              <template v-if="project.analysis.key_features.length">
                <h2>关键功能</h2>
                <ul><li v-for="f in project.analysis.key_features" :key="f">{{ f }}</li></ul>
              </template>
              <template v-if="project.analysis.strengths.length">
                <h2>有证据支持的优点</h2>
                <ul><li v-for="s in project.analysis.strengths" :key="s">{{ s }}</li></ul>
              </template>
              <template v-if="project.analysis.limitations.length">
                <h2>已知限制</h2>
                <ul><li v-for="l in project.analysis.limitations" :key="l">{{ l }}</li></ul>
              </template>
              <template v-if="project.analysis.uncertainties.length">
                <h2>未确认信息</h2>
                <ul><li v-for="u in project.analysis.uncertainties" :key="u">{{ u }}</li></ul>
              </template>
              <p style="font-size: 11.5px; color: var(--muted-dim); margin-top: 14px">
                模型 {{ project.analysis.model_name }} · prompt {{ project.analysis.prompt_version }} · 置信度
                {{ project.analysis.confidence !== null ? `${Math.round(project.analysis.confidence * 100)}%` : '未标注' }}
              </p>
            </div>
          </div>
          <DataState v-else state="empty" title="暂无已审核的中文分析" message="AI/规则草稿需人工审核通过后才会在此展示。" />
        </div>
        <div class="col-4">
          <div class="panel">
            <div class="panel-head"><h2 class="panel-title">证据来源</h2></div>
            <div class="panel-body">
              <template v-if="project.analysis?.evidence.length">
                <div v-for="(ref, index) in project.analysis.evidence" :key="index" class="evidence">
                  <div style="color: var(--fg)">{{ ref.name }}</div>
                  <a :href="ref.url" target="_blank" rel="noopener noreferrer">{{ ref.url }}</a>
                </div>
              </template>
              <p v-else style="font-size: 12.5px; color: var(--muted)">该分析未附带可核验的证据链接。</p>
            </div>
          </div>
        </div>
      </section>

      <section v-else class="panel">
        <div class="panel-head"><h2 class="panel-title">最近发布</h2></div>
        <div class="panel-body">
          <ul v-if="project.releases.length" style="margin: 0; padding: 0; list-style: none; display: grid; gap: 12px">
            <li v-for="release in project.releases" :key="release.tag_name">
              <a :href="release.html_url || '#'" target="_blank" rel="noopener noreferrer" style="font-size: 13px">{{ release.title || release.tag_name }} ↗</a>
              <span style="margin-left: 10px; font-size: 11.5px; color: var(--muted-dim)">{{ formatDate(release.published_at) }}</span>
            </li>
          </ul>
          <DataState v-else state="empty" title="暂无发布记录" message="采集任务尚未获取到该项目的 Release 数据。" />
        </div>
      </section>

      <div v-if="currentTopicKey" class="panel" style="margin-top: var(--gap)">
        <div class="panel-head">
          <h2 class="panel-title">同类项目推荐</h2>
          <RouterLink :to="`/topics/${currentTopicKey}`" class="panel-more">全部 {{ topicLabel(currentTopicKey) }} 项目 →</RouterLink>
        </div>
        <div v-if="related.length" class="panel-body" style="padding: 0">
          <div v-for="(item, index) in related" :key="item.slug" class="rank-row related-row">
            <span class="rank-num" :class="{ top: index === 0, second: index === 1, third: index === 2 }">{{ index + 1 }}</span>
            <SourceAvatar :src="item.avatar_url" :name="item.name" />
            <span class="rank-main">
              <span class="rank-name" style="display: block">{{ item.name }}</span>
              <span class="rank-desc" style="display: block">{{ item.one_liner_zh || item.description_zh || '暂无中文简介' }}</span>
            </span>
            <span class="rank-metric" style="text-align: right">★ {{ formatCompact(item.stars) }}</span>
            <span class="related-actions">
              <RouterLink class="inline-link" :to="{ path: '/compare', query: { repos: `${project.slug},${item.slug}` } }">与当前项目对比</RouterLink>
              <RouterLink class="inline-link" :to="`/projects/${item.slug}`">查看详情</RouterLink>
            </span>
          </div>
        </div>
        <div v-else class="panel-body">
          <p style="font-size: 12.5px; color: var(--muted-dim); margin: 0">该主题下暂无其他已收录项目。</p>
        </div>
      </div>

      <div class="panel" style="margin-top: var(--gap)">
        <div class="panel-head"><h2 class="panel-title">操作</h2></div>
        <div class="panel-body toolbar" style="flex-wrap: wrap; gap: 8px">
          <RouterLink class="btn btn-ghost btn-sm" :to="{ path: '/compare', query: { repos: compareRepos } }">与同类项目对比</RouterLink>
          <RouterLink v-if="currentTopicKey" class="btn btn-ghost btn-sm" :to="`/topics/${currentTopicKey}`">查看类目榜单</RouterLink>
          <RouterLink class="btn btn-ghost btn-sm" to="/rankings">查看排行榜</RouterLink>
          <a class="btn btn-ghost btn-sm" :href="project.repository_url" target="_blank" rel="noopener noreferrer">前往仓库 ↗</a>
        </div>
      </div>

      <footer class="panel" style="margin-top: var(--gap)">
        <div class="panel-body">
          <p style="font-size: 12px; color: var(--muted); margin: 0 0 6px">
            AI 整理 · 人工审核：本页的中文摘要、定位与推荐理由由 AI 或规则生成，经人工审核后发布，疑问可与来源证据链接逐条核对。
          </p>
          <p class="chart-note" style="padding: 0">
            指标口径：Star、Fork、Issues、最近 Push 来自 GitHub 公开接口；本平台采集时间以「采集时间」字段为准，与来源页面显示的更新时间不是同一含义。首次收录时间为本平台首次记录到该项目的日期。
          </p>
        </div>
      </footer>
    </template>
  </div>
</template>

<style scoped>
.related-actions {
  grid-column: 5 / -1;
  display: flex;
  gap: 12px;
  justify-content: flex-end;
  white-space: nowrap;
}

@media (max-width: 900px) {
  .related-row {
    grid-template-columns: 22px 32px minmax(0, 1fr) auto;
    row-gap: 6px;
  }

  .related-actions {
    grid-column: 3 / -1;
    justify-content: flex-start;
  }
}
</style>
