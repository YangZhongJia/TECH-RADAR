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
  recommendationLabel,
  relativeTime,
} from '@/utils/format'
import { localeSignal, t } from '@/utils/i18n'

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

const placeholder = computed(() => t('pd.placeholder'))

const detailTabs = [
  { key: 'overview' as const, labelKey: 'pd.tabOverview' },
  { key: 'analysis' as const, labelKey: 'pd.tabAnalysis' },
  { key: 'releases' as const, labelKey: 'pd.tabReleases' },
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
const deep = computed(() => project.value?.deep_analysis ?? null)
const currentTopicKey = computed(() => project.value?.site_topics?.[0] ?? null)

const topicMap = computed(() => new Map(topics.value.map((topic) => [topic.key, topic])))

function topicLabel(key: string): string {
  const row = topicMap.value.get(key)
  if (!row) return key
  return localeSignal.value.startsWith('zh') ? row.name_zh : row.name_en || row.name_zh
}

const positioningText = computed(() => {
  const current = project.value
  if (!current) return null
  // Prefer the README-grounded deep dive; fall back to the card summary and
  // then the source one-liner.
  return (
    deep.value?.positioning ||
    analysis.value?.summary ||
    current.one_liner_zh ||
    current.description_original ||
    current.description_zh ||
    null
  )
})

// The audience list is never empty: LLM output when available, otherwise the
// category/topic inference, otherwise the project's own declared purpose.
// True when the audience list is an inference rather than a claim the source
// makes. The AI deep dive is still an inference, so it keeps the badge; only
// the wording of the note changes.
const audienceIsInferred = computed(() => {
  if ((deep.value?.target_users ?? []).length) return true
  const fromAnalysis = analysis.value?.target_users ?? []
  return fromAnalysis.length === 0 || analysis.value?.model_provider === 'rule'
})

const audienceBadge = computed(() =>
  (deep.value?.target_users ?? []).length ? t('pd.audienceAiInferred') : t('pd.audienceInferred'),
)

const audienceNote = computed(() =>
  (deep.value?.target_users ?? []).length ? t('pd.deepTargetNote') : t('pd.audienceNote'),
)

const targetUsers = computed(() => {
  const fromDeep = deep.value?.target_users ?? []
  if (fromDeep.length) return fromDeep
  const fromAnalysis = analysis.value?.target_users ?? []
  if (fromAnalysis.length) return fromAnalysis
  const current = project.value
  if (!current) return []
  const out: string[] = []

  for (const key of current.site_topics ?? []) {
    out.push(`${t('pd.audienceTopicPre')}${topicLabel(key)}${t('pd.audienceTopicPost')}`)
  }
  if (current.primary_language) out.push(`${current.primary_language} ${t('pd.audienceLanguage')}`)
  if (current.category_key) out.push(`${t('pd.audienceCategoryPre')}${categoryName(current.category_key)}${t('pd.audienceCategoryPost')}`)
  return out.slice(0, 4)
})

// Real use cases when the deep dive exists; topic tags are only the fallback,
// because a tag list repeated as "scenarios" tells the reader nothing.
const scenarioList = computed(() =>
  (project.value?.site_topics ?? []).map((key) => {
    const info = topicMap.value.get(key)
    const label = info ? (localeSignal.value.startsWith('zh') ? info.name_zh : info.name_en || info.name_zh) : key
    return { key, label, desc: info?.description ?? null }
  }),
)

const useCaseList = computed(() => deep.value?.use_cases ?? [])

const deployNote = computed(() => {
  const current = project.value
  if (!current) return null
  const hasLicense = Boolean(current.license_spdx)
  const hasReleases = current.releases.length > 0
  if (!hasLicense && !hasReleases && !current.primary_language) return null
  const facts: string[] = []
  if (current.primary_language) facts.push(`${t('pd.factLanguage')} ${current.primary_language}`)
  facts.push(hasLicense ? `${t('pd.factLicense')} ${current.license_spdx}` : t('pd.factNoLicense'))
  if (hasReleases) facts.push(`${t('pd.factReleasesPre')} ${current.releases.length} ${t('pd.factReleasesPost')}`)
  const docs = hasReleases ? t('pd.docsWithReleases') : t('pd.docsPlain')
  return `${facts.join(t('pd.listSep'))}${t('pd.deployPre')}${docs}${t('pd.deployPost')}`
})

const coreFeatures = computed(() => {
  const fromDeep = deep.value?.key_features ?? []
  return fromDeep.length ? fromDeep : (analysis.value?.key_features ?? [])
})

const limitsAndRisks = computed(() => {
  const seen = new Set<string>()
  const merged: string[] = []
  for (const raw of [...(deep.value?.limitations ?? []), ...(analysis.value?.limitations ?? []), ...(project.value?.risks ?? [])]) {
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
    label: t('pd.riskMaintenance'),
    ok: !current.archived && (!current.pushed_at || Date.now() - new Date(current.pushed_at).getTime() < 180 * 864e5),
    detail: current.archived
      ? t('pd.riskArchived')
      : current.pushed_at
        ? `${t('pd.riskRecentPush')} ${formatDate(current.pushed_at)}`
        : t('pd.riskNoPush'),
  })
  checks.push({
    label: t('pd.riskLicense'),
    ok: Boolean(current.license_spdx) && !['NOASSERTION', 'OTHER'].includes(current.license_spdx as string),
    detail: current.license_spdx && !['NOASSERTION', 'OTHER'].includes(current.license_spdx)
      ? `${current.license_spdx}${t('pd.riskLicensePost')}`
      : t('pd.riskLicenseMissing'),
  })
  checks.push({
    label: t('pd.riskSnapshots'),
    ok: (current.snapshot_count ?? 0) >= 2,
    detail: (current.snapshot_count ?? 0) >= 2
      ? `${current.snapshot_count} ${t('pd.snapshotsUnit')}${t('pd.riskSnapshotsOk')}`
      : t('pd.riskSnapshotsPoor'),
  })
  checks.push({
    label: t('pd.riskQuality'),
    ok: false,
    detail: t('pd.riskQualityDetail'),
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
    seriesError.value = err instanceof ApiError ? err.message : t('pd.chartEmptyDefault')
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
    error.value = err instanceof ApiError ? err.message : t('pd.loadFailed')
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
    <DataState v-else-if="error" state="error" :message="error" />
    <template v-else-if="project">
      <nav style="font-size: 12px; color: var(--muted-dim); margin-bottom: 14px">
        <RouterLink to="/projects" style="color: var(--muted)">{{ t('nav.projects') }}</RouterLink>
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
                <span v-if="project.archived" class="chip danger">{{ t('pd.archived') }}</span>
                <span v-if="project.analysis?.recommendation_label" class="chip success">
                  {{ recommendationLabel(project.analysis.recommendation_label) }}
                </span>
              </div>
              <p style="margin-top: 12px; color: var(--fg); font-size: 14px; line-height: 1.65">
                {{ project.one_liner_zh || project.description_original || project.description_zh || t('card.noSummary') }}
              </p>
              <div style="display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px">
                <a class="btn btn-primary btn-sm" :href="project.repository_url" target="_blank" rel="noopener noreferrer">{{ t('pd.visitRepo') }}</a>
                <a v-if="project.homepage_url" class="btn btn-ghost btn-sm" :href="project.homepage_url" target="_blank" rel="noopener noreferrer">{{ t('pd.visitSite') }}</a>
              </div>
              <p style="margin-top: auto; padding-top: 16px; font-size: 11.5px; color: var(--muted-dim); line-height: 1.7">
                {{ t('pd.includeBasis') }}
              </p>
            </div>
          </div>
        </div>

        <div class="panel" style="padding: 18px; display: grid; gap: 14px">
          <div class="kv">
            <dt>Star</dt>
            <dd class="rank-metric" style="text-align: left">{{ formatNumber(project.stars) }}</dd>
            <dt>{{ t('pd.starsDelta24') }}</dt>
            <dd class="rank-metric" style="text-align: left; color: var(--success)">{{ project.stars_delta_24h > 0 ? `+${formatNumber(project.stars_delta_24h)}` : '—' }}</dd>
            <dt>{{ t('pd.starsDelta7') }}</dt>
            <dd class="rank-metric" style="text-align: left">{{ project.stars_delta_7d > 0 ? `+${formatNumber(project.stars_delta_7d)}` : '—' }}</dd>
            <dt>Fork</dt>
            <dd class="rank-metric" style="text-align: left">{{ formatNumber(project.forks) }}</dd>
            <dt>Open Issues</dt>
            <dd class="rank-metric" style="text-align: left">{{ formatNumber(project.open_issues) }}</dd>
            <dt>{{ t('pd.snapshotCount') }}</dt>
            <dd>{{ project.snapshot_count }}</dd>
            <dt>{{ t('pd.lastPush') }}</dt>
            <dd>{{ formatDate(project.pushed_at) }}</dd>
            <dt>{{ t('intel.collectedAt') }}</dt>
            <dd>{{ formatDate(project.last_seen_at, true) }}</dd>
          </div>
          <p style="font-size: 11.5px; color: var(--muted-dim); border-top: 1px solid var(--border); padding-top: 10px">
            {{ t('pd.dataSource') }}
          </p>
        </div>
      </section>

      <div class="tabs detail-tabs" role="tablist" :aria-label="t('pd.tabsLabel')">
        <button
          v-for="item in detailTabs"
          :key="item.key"
          class="tab"
          :class="{ active: tab === item.key }"
          role="tab"
          :aria-selected="tab === item.key"
          @click="tab = item.key"
        >
          {{ t(item.labelKey) }}
        </button>
      </div>

      <section v-if="tab === 'overview'" class="detail-masonry">
        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">{{ t('pd.positioning') }}</h2></div>
          <div class="panel-body prose">
            <p v-if="positioningText">{{ positioningText }}</p>
            <p v-else style="color: var(--muted-dim)">{{ placeholder }}</p>
          </div>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('pd.audience') }}</h2>
            <span v-if="audienceIsInferred" class="chip" style="margin-left: auto">{{ audienceBadge }}</span>
          </div>
          <div class="panel-body">
            <ul class="prose" style="margin: 0; padding-left: 18px; display: grid; gap: 6px">
              <li v-for="user in targetUsers" :key="user">{{ user }}</li>
            </ul>
            <p v-if="audienceIsInferred" class="chart-note" style="padding: 10px 0 0">
              {{ audienceNote }}
            </p>
          </div>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">{{ t('pd.features') }}</h2></div>
          <div class="panel-body">
            <ul v-if="coreFeatures.length" class="prose" style="margin: 0; padding-left: 18px; display: grid; gap: 6px">
              <li v-for="feature in coreFeatures" :key="feature">{{ feature }}</li>
            </ul>
            <p v-else style="font-size: 12.5px; color: var(--muted-dim); margin: 0">{{ placeholder }}</p>
          </div>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">{{ t('pd.scenarios') }}</h2></div>
          <div class="panel-body">
            <template v-if="useCaseList.length">
              <div v-for="c in useCaseList" :key="c.title" class="evidence" style="border-left-color: var(--border)">
                <div style="color: var(--fg)">{{ c.title }}</div>
                <div style="font-size: 12px; color: var(--muted); line-height: 1.65">{{ c.body }}</div>
              </div>
            </template>
            <template v-else-if="scenarioList.length">
              <div v-for="scenario in scenarioList" :key="scenario.key" class="evidence" style="border-left-color: var(--border)">
                <RouterLink :to="`/topics/${scenario.key}`" class="inline-link" style="color: var(--fg)">{{ scenario.label }}</RouterLink>
                <div style="font-size: 11.5px; color: var(--muted-dim)">{{ scenario.desc || t('pd.scenarioNoNote') }}</div>
              </div>
            </template>
            <p v-else style="font-size: 12.5px; color: var(--muted-dim); margin: 0">{{ placeholder }}</p>
          </div>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">{{ t('pd.limits') }}</h2></div>
          <div class="panel-body">
            <ul v-if="limitsAndRisks.length" class="prose" style="margin: 0; padding-left: 18px; display: grid; gap: 6px">
              <li v-for="item in limitsAndRisks" :key="item">{{ item }}</li>
            </ul>
            <p v-else style="font-size: 12.5px; color: var(--muted-dim); margin: 0">{{ t('pd.noLimits') }}</p>
          </div>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">{{ t('pd.deploy') }}</h2></div>
          <div class="panel-body">
            <p v-if="deployNote" style="font-size: 12.5px; color: var(--muted); margin: 0; line-height: 1.7">{{ deployNote }}</p>
            <p v-else style="font-size: 12.5px; color: var(--muted-dim); margin: 0">{{ placeholder }}</p>
          </div>
        </div>

        <div class="panel masonry-item span-2">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('pd.chartTitle') }}</h2>
            <div class="tabs" style="margin-left: auto">
              <button v-for="r in (['7d', '30d', '90d'] as const)" :key="r" class="tab" :class="{ active: range === r }" @click="range = r">{{ r }}</button>
            </div>
          </div>
          <BaseChart v-if="series && series.points.length" :option="chartOption" height="280px" :label="t('pd.chartLabel')" />
          <DataState v-else state="empty" :title="t('pd.chartEmptyTitle')" :message="series?.missing_note || seriesError || t('pd.chartEmptyDefault')" />
          <p class="chart-note">{{ series?.missing_note || t('pd.chartNote') }}</p>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">{{ t('pd.snapshot') }}</h2></div>
          <div class="panel-body">
            <div class="kv kv-wide">
              <dt>Star</dt>
              <dd class="rank-metric" style="text-align: left">{{ formatNumber(project.stars) }}</dd>
              <dt>Fork</dt>
              <dd class="rank-metric" style="text-align: left">{{ formatNumber(project.forks) }}</dd>
              <dt>{{ t('pd.issuesShort') }}</dt>
              <dd>{{ formatNumber(project.open_issues) }}</dd>
              <dt>{{ t('pd.language') }}</dt>
              <dd>{{ project.primary_language || t('common.unlabeled') }}</dd>
              <dt>{{ t('pd.license') }}</dt>
              <dd>{{ project.license_spdx || t('common.unlabeled') }}</dd>
              <dt>{{ t('pd.lastPush') }}</dt>
              <dd>{{ formatDate(project.pushed_at) }}</dd>
              <dt>{{ t('pd.firstSeen') }}</dt>
              <dd>{{ formatDate(project.first_seen_at) }}</dd>
              <dt>{{ t('pd.snapshotQty') }}</dt>
              <dd>{{ project.snapshot_count }}</dd>
              <dt>{{ t('intel.collectedAt') }}</dt>
              <dd>{{ formatDate(project.last_seen_at, true) }}</dd>
              <template v-if="project.stars_delta_30d > 0">
                <dt>{{ t('pd.starsDelta30') }}</dt>
                <dd style="color: var(--success)">+{{ formatNumber(project.stars_delta_30d) }}</dd>
              </template>
            </div>
          </div>
        </div>

        <div class="panel masonry-item">
          <div class="panel-head"><h2 class="panel-title">{{ t('pd.risk') }}</h2></div>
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
          <div class="panel-head"><h2 class="panel-title">{{ t('pd.sources') }}</h2></div>
          <div class="panel-body" style="display: flex; flex-wrap: wrap; gap: 14px; align-items: baseline">
            <div v-for="ref in project.evidence" :key="ref.url" class="evidence" style="margin: 0">
              <a :href="ref.url" target="_blank" rel="noopener noreferrer">{{ ref.name }} ↗</a>
              <span style="font-size: 11px; color: var(--muted-dim)">{{ t('pd.observedAt') }} {{ formatDate(ref.observed_at, true) }}</span>
            </div>
            <span style="font-size: 11.5px; color: var(--muted-dim)">
              {{ t('pd.firstDiscovered') }} {{ formatDate(project.first_seen_at) }} · {{ t('pd.lastCollected') }} {{ relativeTime(project.last_seen_at) }}
            </span>
          </div>
        </div>
      </section>
      <section v-else-if="tab === 'analysis'" class="grid grid-12 detail-grid">
        <div class="col-8">
          <!-- Deep dive: long-form, README-grounded. Rendered first because it is
               what the reader came for; the short analysis below is the fallback. -->
          <div v-if="deep" class="panel">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('pd.deepBadge') }}</h2>
              <span class="chip accent" style="margin-left: auto">{{ deep.model_name || 'AI' }}</span>
            </div>
            <div class="panel-body prose">
              <template v-if="deep.positioning">
                <h2>{{ t('pd.deepPositioning') }}</h2>
                <p>{{ deep.positioning }}</p>
              </template>
              <template v-if="deep.problem_solved">
                <h2>{{ t('pd.problemSolved') }}</h2>
                <p>{{ deep.problem_solved }}</p>
              </template>
              <template v-if="deep.how_it_works">
                <h2>{{ t('pd.deepHowItWorks') }}</h2>
                <p>{{ deep.how_it_works }}</p>
              </template>
              <template v-if="deep.key_features.length">
                <h2>{{ t('pd.keyFeatures') }}</h2>
                <ul><li v-for="f in deep.key_features" :key="f">{{ f }}</li></ul>
              </template>
              <template v-if="deep.use_cases.length">
                <h2>{{ t('pd.deepUseCases') }}</h2>
                <div v-for="c in deep.use_cases" :key="c.title" class="use-case">
                  <div class="use-case-title">{{ c.title }}</div>
                  <p>{{ c.body }}</p>
                </div>
              </template>
              <template v-if="deep.strengths.length">
                <h2>{{ t('pd.strengths') }}</h2>
                <ul><li v-for="x in deep.strengths" :key="x">{{ x }}</li></ul>
              </template>
              <template v-if="deep.limitations.length">
                <h2>{{ t('pd.knownLimits') }}</h2>
                <ul><li v-for="x in deep.limitations" :key="x">{{ x }}</li></ul>
              </template>
              <template v-if="deep.adoption_notes.length">
                <h2>{{ t('pd.deepAdoption') }}</h2>
                <ul><li v-for="x in deep.adoption_notes" :key="x">{{ x }}</li></ul>
              </template>
              <template v-if="deep.getting_started">
                <h2>{{ t('pd.deepGettingStarted') }}</h2>
                <p>{{ deep.getting_started }}</p>
              </template>
              <p style="font-size: 11.5px; color: var(--muted-dim); margin-top: 14px">
                {{ t('pd.deepMeta') }} · prompt {{ deep.prompt_version }}<template v-if="deep.generated_at"> · {{ formatDate(deep.generated_at) }}</template>
              </p>
            </div>
          </div>

          <div v-else-if="project.analysis" class="panel">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('pd.analysisTitle') }}</h2>
              <span class="chip" :class="project.analysis.ai_generated ? 'accent' : ''" style="margin-left: auto">
                {{ project.analysis.ai_generated ? t('pd.analysisAi') : t('pd.analysisRule') }}
              </span>
            </div>
            <div class="panel-body prose">
              <p>{{ project.analysis.summary }}</p>
              <template v-if="project.analysis.problem_solved">
                <h2>{{ t('pd.problemSolved') }}</h2>
                <p>{{ project.analysis.problem_solved }}</p>
              </template>
              <template v-if="project.analysis.key_features.length">
                <h2>{{ t('pd.keyFeatures') }}</h2>
                <ul><li v-for="f in project.analysis.key_features" :key="f">{{ f }}</li></ul>
              </template>
              <template v-if="project.analysis.strengths.length">
                <h2>{{ t('pd.strengths') }}</h2>
                <ul><li v-for="s in project.analysis.strengths" :key="s">{{ s }}</li></ul>
              </template>
              <template v-if="project.analysis.limitations.length">
                <h2>{{ t('pd.knownLimits') }}</h2>
                <ul><li v-for="l in project.analysis.limitations" :key="l">{{ l }}</li></ul>
              </template>
              <template v-if="project.analysis.uncertainties.length">
                <h2>{{ t('pd.uncertainties') }}</h2>
                <ul><li v-for="u in project.analysis.uncertainties" :key="u">{{ u }}</li></ul>
              </template>
              <p style="font-size: 11.5px; color: var(--muted-dim); margin-top: 14px">
                {{ t('pd.analysisMetaModel') }} {{ project.analysis.model_name }} · prompt {{ project.analysis.prompt_version }} · {{ t('pd.analysisMetaConfidence') }}
                {{ project.analysis.confidence !== null ? `${Math.round(project.analysis.confidence * 100)}%` : t('pd.confidenceUnlabeled') }}
              </p>
            </div>
          </div>
          <DataState v-else state="empty" :title="t('pd.analysisEmptyTitle')" :message="t('pd.deepEmpty')" />
        </div>
        <div class="col-4">
          <div class="panel">
            <div class="panel-head"><h2 class="panel-title">{{ t('pd.evidenceSources') }}</h2></div>
            <div class="panel-body">
              <template v-if="project.analysis?.evidence.length">
                <div v-for="(ref, index) in project.analysis.evidence" :key="index" class="evidence">
                  <div style="color: var(--fg)">{{ ref.name }}</div>
                  <a :href="ref.url" target="_blank" rel="noopener noreferrer">{{ ref.url }}</a>
                </div>
              </template>
              <p v-else style="font-size: 12.5px; color: var(--muted)">{{ t('pd.evidenceMissing') }}</p>
            </div>
          </div>
        </div>
      </section>

      <section v-else class="panel">
        <div class="panel-head"><h2 class="panel-title">{{ t('pd.recentReleases') }}</h2></div>
        <div class="panel-body">
          <ul v-if="project.releases.length" style="margin: 0; padding: 0; list-style: none; display: grid; gap: 12px">
            <li v-for="release in project.releases" :key="release.tag_name">
              <a :href="release.html_url || '#'" target="_blank" rel="noopener noreferrer" style="font-size: 13px">{{ release.title || release.tag_name }} ↗</a>
              <span style="margin-left: 10px; font-size: 11.5px; color: var(--muted-dim)">{{ formatDate(release.published_at) }}</span>
            </li>
          </ul>
          <DataState v-else state="empty" :title="t('pd.releasesEmptyTitle')" :message="t('pd.releasesEmptyMessage')" />
        </div>
      </section>

      <div v-if="currentTopicKey" class="panel" style="margin-top: var(--gap)">
        <div class="panel-head">
          <h2 class="panel-title">{{ t('pd.relatedTitle') }}</h2>
          <RouterLink :to="`/topics/${currentTopicKey}`" class="panel-more">{{ t('pd.relatedAll') }} {{ topicLabel(currentTopicKey) }} {{ t('pd.relatedAllSuffix') }}</RouterLink>
        </div>
        <div v-if="related.length" class="panel-body" style="padding: 0">
          <div v-for="(item, index) in related" :key="item.slug" class="rank-row related-row">
            <span class="rank-num" :class="{ top: index === 0, second: index === 1, third: index === 2 }">{{ index + 1 }}</span>
            <SourceAvatar :src="item.avatar_url" :name="item.name" />
            <span class="rank-main">
              <span class="rank-name" style="display: block">{{ item.name }}</span>
              <span class="rank-desc" style="display: block">{{ item.one_liner_zh || item.description_zh || t('pd.relatedNoSummary') }}</span>
            </span>
            <span class="rank-metric" style="text-align: right">★ {{ formatCompact(item.stars) }}</span>
            <span class="related-actions">
              <RouterLink class="inline-link" :to="{ path: '/compare', query: { repos: `${project.slug},${item.slug}` } }">{{ t('pd.compareWithCurrent') }}</RouterLink>
              <RouterLink class="inline-link" :to="`/projects/${item.slug}`">{{ t('pd.viewDetail') }}</RouterLink>
            </span>
          </div>
        </div>
        <div v-else class="panel-body">
          <p style="font-size: 12.5px; color: var(--muted-dim); margin: 0">{{ t('pd.relatedEmpty') }}</p>
        </div>
      </div>

      <div class="panel" style="margin-top: var(--gap)">
        <div class="panel-head"><h2 class="panel-title">{{ t('pd.actions') }}</h2></div>
        <div class="panel-body toolbar" style="flex-wrap: wrap; gap: 8px">
          <RouterLink class="btn btn-ghost btn-sm" :to="{ path: '/compare', query: { repos: compareRepos } }">{{ t('pd.compareSimilar') }}</RouterLink>
          <RouterLink v-if="currentTopicKey" class="btn btn-ghost btn-sm" :to="`/topics/${currentTopicKey}`">{{ t('pd.viewTopicRanking') }}</RouterLink>
          <RouterLink class="btn btn-ghost btn-sm" to="/rankings">{{ t('common.viewRankings') }}</RouterLink>
          <a class="btn btn-ghost btn-sm" :href="project.repository_url" target="_blank" rel="noopener noreferrer">{{ t('pd.goRepo') }}</a>
        </div>
      </div>

      <footer class="panel" style="margin-top: var(--gap)">
        <div class="panel-body">
          <p style="font-size: 12px; color: var(--muted); margin: 0 0 6px">
            {{ t('pd.footerAi') }}
          </p>
          <p class="chart-note" style="padding: 0">
            {{ t('pd.footerMetrics') }}
          </p>
        </div>
      </footer>
    </template>
  </div>
</template>

<style scoped>
.use-case { margin-bottom: 14px; }
.use-case-title {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--fg);
  margin-bottom: 4px;
}
.use-case p { margin: 0; }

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
