<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRefreshOnVisible } from '@/composables/useRefreshOnVisible'
import { useTilt } from '@/composables/useTilt'
import { RouterLink, useRouter } from 'vue-router'
import type { EChartsCoreOption } from 'echarts/core'
import { api, ApiError } from '@/api/client'
import type { OverviewData, RankingData } from '@/types/api'
import { topicLabel } from '@/utils/topics'
import { t } from '@/utils/i18n'
import { metricLabel, metricWindow, rankingName, reportHeading } from '@/utils/labels'
import BaseChart from '@/components/BaseChart.vue'
import CountUpValue from '@/components/CountUpValue.vue'
import DataState from '@/components/DataState.vue'
import RadarGlobe from '@/components/RadarGlobe.vue'
import ProjectCard from '@/components/ProjectCard.vue'
import TopicGrid from '@/components/TopicGrid.vue'
import type { Topic } from '@/types/api'
import SourceAvatar from '@/components/SourceAvatar.vue'
import { chartPalette, themeSignal } from '@/utils/theme'
import {
  categoryName,
  formatCompact,
  formatDate,
  formatDelta,
  formatNumber,
  relativeTime,
} from '@/utils/format'

const router = useRouter()
// The hero banner reacts to the pointer like a weighted plate. Only transform
// and one CSS custom property are written, so the card never reflows.
const heroRef = ref<HTMLElement | null>(null)
useTilt(heroRef, { maxTilt: 7, lift: 8 })
const loading = ref(true)
const error = ref<string | null>(null)
const data = ref<OverviewData | null>(null)
const trendRange = ref<'24h' | '7d' | '30d'>('24h')

// Cadence wording lives per locale; the API only reports the minute count.
const syncCadence = computed(() => {
  const minutes = data.value?.freshness?.sync_interval_minutes ?? 0
  if (!minutes) return t('home.statSyncFallback')
  if (minutes >= 60) return t('home.statSyncHours').replace('{n}', String(Math.round(minutes / 60)))
  return t('home.statSyncMinutes').replace('{n}', String(minutes))
})
const trend = ref<{ labels: string[]; series: { key: string; name: string; values: number[] }[]; note: string } | null>(null)
const rankingTab = ref<string>('github_24h')
const topics = ref<Topic[]>([])
const hotTopics = computed(() =>
  [...topics.value].sort((a, b) => b.count - a.count).slice(0, 10),
)

const rankTabs = computed(() =>
  (data.value?.rankings ?? []).map((r) => ({
    key: r.key,
    label: rankingName(r.key, r.name),
  })),
)

const activeRanking = computed<RankingData | undefined>(
  () => data.value?.rankings.find((r) => r.key === rankingTab.value) ?? data.value?.rankings[0],
)

const reportDate = computed(() => data.value?.report_date ?? null)

// True once the hero's WebGL globe is actually drawing; the static cut-out is
// only the fallback for a missing context or a reduced-motion preference.
const globeLive = ref(false)

// The globe plots the project ranking this view already loaded, so it never
// issues a second overview request for the same snapshot.
const globeEntries = computed(() => {
  const ranking =
    data.value?.rankings.find((r) => r.entity_type === 'project') ?? data.value?.rankings[0]
  return ranking?.entries ?? []
})

const chartOption = computed<EChartsCoreOption>(() => {
  const labels = trend.value?.labels ?? []
  const colors = ['#3b82f6', '#a78bfa', '#22d3ee', '#f59e0b']
  const palette = chartPalette(themeSignal.value)
  return {
    backgroundColor: 'transparent',
    grid: { left: 34, right: 12, top: 30, bottom: 24 },
    tooltip: { trigger: 'axis', backgroundColor: palette.tooltipBg, borderColor: palette.tooltipBorder, textStyle: { color: palette.text } },
    legend: {
      top: 0,
      right: 0,
      itemWidth: 8,
      itemHeight: 8,
      icon: 'circle',
      textStyle: { color: palette.muted, fontSize: 11 },
    },
    xAxis: {
      type: 'category',
      data: labels,
      boundaryGap: false,
      axisLine: { lineStyle: { color: palette.rule } },
      axisTick: { show: false },
      axisLabel: { color: palette.muted, fontSize: 10.5 },
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      splitLine: { lineStyle: { color: palette.rule, type: 'dashed' } },
      axisLabel: { color: palette.muted, fontSize: 10.5 },
    },
    series: (trend.value?.series ?? []).map((s, i) => ({
      name: s.name,
      type: 'line' as const,
      smooth: false,
      symbol: 'circle',
      symbolSize: 4,
      data: s.values,
      lineStyle: { width: 1.8, color: colors[i % colors.length] },
      itemStyle: { color: colors[i % colors.length] },
      areaStyle: { opacity: 0.06, color: colors[i % colors.length] },
    })),
  }
})

async function loadTrend() {
  try {
    const res = await fetch(`/api/v1/stats/trends?range=${trendRange.value}`).then((r) => r.json())
    trend.value = res.data
  } catch {
    trend.value = null
  }
}

async function loadTopics() {
  try {
    const res = await api.topics()
    topics.value = res.data
  } catch {
    topics.value = []
  }
}

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await api.overview()
    data.value = res.data
    if (res.data.rankings[0]) rankingTab.value = res.data.rankings[0].key
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('home.loadFail')
  } finally {
    loading.value = false
  }
}

function setRange(range: '24h' | '7d' | '30d') {
  trendRange.value = range
  loadTrend()
}

onMounted(() => {
  load()
  loadTrend()
  loadTopics()
})

useRefreshOnVisible(load)
const timelineTop = computed(() => data.value?.timeline.slice(0, 4) ?? [])

const compareList = ref<string[]>([])
function addToCompare(slug: string) {
  if (!compareList.value.includes(slug)) compareList.value.push(slug)
  compareList.value = compareList.value.slice(-4)
  router.push({ name: 'compare', query: { repos: compareList.value.join(',') } })
}

</script>

<template>
  <div class="page">
    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <template v-else-if="data">
      <section ref="heroRef" class="hero tilt glass">
        <div class="hero-glow" aria-hidden="true"></div>
        <div class="hero-media" aria-hidden="true">
          <picture v-if="!globeLive">
            <source srcset="/media/earth.webp" type="image/webp" />
            <img src="/media/earth.png" alt="" width="1024" height="1024" decoding="async" />
          </picture>
        </div>
        <RadarGlobe :entries="globeEntries" @live="globeLive = true" />
        <div class="hero-inner">
          <div class="hero-copy">
            <span class="hero-date">
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="4" y="5" width="16" height="16" rx="2" /><path d="M4 10h16M9 3v4M15 3v4" stroke-linecap="round" /></svg>
              <strong>{{ reportDate ? formatDate(reportDate) : t('home.awaitReport') }}</strong>
              <span v-if="data.report_title">· {{ reportHeading(reportDate, data.report_title) }}</span>
            </span>
            <h1 class="hero-wordmark">TECH <span class="accent">RADAR</span></h1>
            <p class="hero-line">{{ t('home.heroLine') }}</p>
            <p class="hero-sub">{{ t('home.heroSub') }}</p>
            <div class="hero-actions">
              <RouterLink class="btn btn-primary" to="/daily">
                {{ t('home.ctaDaily') }}
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 12h13M13 6l6 6-6 6" stroke-linecap="round" stroke-linejoin="round" /></svg>
              </RouterLink>
              <RouterLink class="btn btn-ghost" to="/rankings">{{ t('home.ctaRankings') }}</RouterLink>
            </div>
          </div>
          <aside class="hero-stats" :aria-label="t('home.heroSideAria')">
            <div class="hero-stat">
              <strong class="hero-stat-value"><CountUpValue :target="data.metrics[0]?.value ?? 0" /></strong>
              <span class="hero-stat-label">{{ t('home.statProjects') }}</span>
            </div>
            <div class="hero-stat">
              <strong class="hero-stat-value"><CountUpValue :target="data.freshness.total_stars" /></strong>
              <span class="hero-stat-label">{{ t('home.statStars') }}</span>
            </div>
            <div class="hero-stat">
              <strong class="hero-stat-value"><CountUpValue :target="data.freshness.sources_watched" /></strong>
              <span class="hero-stat-label">{{ t('home.statSources') }}</span>
            </div>
            <p class="hero-stat-foot">
              <span class="hero-pulse" aria-hidden="true"></span>
              <span>{{ t('home.statRuns') }} <b>{{ formatNumber(data.freshness.runs_today) }}</b></span>
              <span class="hero-stat-sep" aria-hidden="true">·</span>
              <span>{{ syncCadence }}</span>
            </p>
          </aside>
        </div>
      </section>

      <section class="metric-strip" :aria-label="t('home.metricsAria')">
        <article v-for="(metric, index) in data.metrics" :key="metric.label" class="metric glass">
          <span class="metric-icon" :class="`metric-icon--${index}`" aria-hidden="true">
            <svg v-if="index === 0" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v11a2.5 2.5 0 0 1-2.5 2.5h-11A2.5 2.5 0 0 1 4 17.5v-11Z" /><path d="M8 10h8M8 14h5" stroke-linecap="round" /></svg>
            <svg v-else-if="index === 1" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="12" r="8.5" /><path d="M12 7.5V12l3.2 2" stroke-linecap="round" /></svg>
            <svg v-else-if="index === 2" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M12 3.5l2.6 5.4 5.9.8-4.3 4.2 1.1 5.9-5.3-2.8-5.3 2.8 1.1-5.9L3.5 9.7l5.9-.8L12 3.5Z" stroke-linejoin="round" /></svg>
            <svg v-else-if="index === 3" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="7" y="7" width="10" height="10" rx="2" /><path d="M10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4" stroke-linecap="round" /></svg>
            <svg v-else width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="4" y="8" width="16" height="11" rx="3" /><path d="M12 4v4M8.5 13h.01M15.5 13h.01" stroke-linecap="round" /><path d="M9.5 16.5h5" stroke-linecap="round" /></svg>
          </span>
          <div style="min-width: 0">
            <div class="metric-value"><CountUpValue :target="metric.value" format="compact" /></div>
            <div class="metric-label">{{ metricLabel(metric.label) }}</div>
            <div class="metric-window">{{ metricWindow(metric.window) }}</div>
          </div>
        </article>
      </section>

      <section class="grid grid-12" style="margin-top: var(--gap)">
        <div class="col-7">
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2c1.9 3 2.7 5.2 2.7 7.3 0 1.3-.5 2.4-1.2 3.2.9-.2 1.7-.7 2.3-1.4.9 1.4 1.4 2.9 1.4 4.4A6.2 6.2 0 0 1 12 22a6.2 6.2 0 0 1-5.2-6.5c0-2.3 1-4.3 2.6-6.3.3 1.1.8 1.9 1.5 2.4.3-3.3 1-6.4 1.1-9.6Z" /></svg>
                {{ t('home.trendingTitle') }}
              </h2>
              <RouterLink class="panel-more" to="/daily">{{ t('home.moreDaily') }}</RouterLink>
            </div>
            <div>
              <RouterLink
                v-for="(item, index) in data.highlights"
                :key="item.slug"
                :to="`/projects/${item.slug}`"
                class="rank-row compact"
              >
                <span class="rank-num" :class="{ top: index === 0, second: index === 1, third: index === 2 }">{{ index + 1 }}</span>
                <SourceAvatar :src="item.avatar_url" :name="item.name" />
                <span class="rank-main">
                  <span class="rank-name" style="display: block">{{ item.name }}</span>
                  <span class="rank-desc" style="display: block">{{ item.one_liner_zh || item.description_zh }}</span>
                </span>
                <span style="display: grid; gap: 4px; justify-items: end">
                  <span class="chip accent">{{ topicLabel(item.site_topics) }}</span>
                  <span style="font-size: 11px; color: var(--muted-dim)">{{ item.primary_language || t('card.langUnlabeled') }}</span>
                </span>
              </RouterLink>
              <p v-if="!data.highlights.length" class="state">{{ t('home.emptyHighlights') }}</p>
            </div>
          </div>
        </div>

        <div class="col-5">
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M7 4h10v4a5 5 0 0 1-10 0V4Z" /><path d="M7 5H4v2a3 3 0 0 0 3 3M17 5h3v2a3 3 0 0 1-3 3M12 13v4M9 20h6" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" /></svg>
                {{ t('home.rankingsTitle') }}
              </h2>
              <RouterLink class="panel-more" to="/rankings">{{ t('home.allRankings') }}</RouterLink>
            </div>
            <div class="panel-body" style="padding-bottom: 6px">
              <div class="tabs" role="tablist" :aria-label="t('home.rankTabsAria')">
                <button
                  v-for="tab in rankTabs"
                  :key="tab.key"
                  class="tab"
                  :class="{ active: rankingTab === tab.key }"
                  role="tab"
                  :aria-selected="rankingTab === tab.key"
                  @click="rankingTab = tab.key"
                >
                  {{ tab.label }}
                </button>
              </div>
            </div>
            <Transition name="rank-swap" mode="out-in">
              <div v-if="activeRanking" :key="activeRanking.key">
                <RouterLink
                  v-for="(entry, index) in activeRanking.entries.slice(0, 5)"
                  :key="entry.slug"
                  :to="`/${entry.entity_type === 'project' ? 'projects' : entry.entity_type === 'agent' ? 'agents' : 'models'}/${entry.slug}`"
                  class="rank-row compact"
                  :class="{ 'rank-hot': entry.rank <= 3 }"
                  :style="{ animationDelay: `${Math.min(index, 6) * 40}ms` }"
                >
                  <span class="rank-num" :class="{ top: entry.rank === 1, second: entry.rank === 2, third: entry.rank === 3 }">{{ entry.rank }}</span>
                  <SourceAvatar :src="entry.avatar_url" :name="entry.name" />
                  <span class="rank-main">
                    <span class="rank-name" style="display: block">{{ entry.name }}</span>
                    <span class="rank-desc" style="display: block">{{ entry.subtitle }}</span>
                  </span>
                  <span class="rank-heat" style="text-align: right">
                    <span class="rank-metric" style="display: block">{{ entry.metric_label === 'Star' ? `★ ${formatCompact(entry.metric_value)}` : entry.metric_value?.toFixed(1) }}</span>
                    <span class="rank-delta" :class="{ flat: entry.trend === 'flat' }" style="display: block">{{ entry.delta ? formatDelta(entry.delta) : '—' }}</span>
                  </span>
                </RouterLink>
                <p class="chart-note">
                  {{ rankingName(activeRanking.key, activeRanking.name) }} {{ t('home.rankMeta') }}
                  {{ formatDate(activeRanking.calculated_at, true) }}
                </p>
              </div>
            </Transition>
          </div>
        </div>
      </section>

      <section class="grid grid-12 home-triad" style="margin-top: var(--gap)">
        <div class="col-4">
          <div class="panel panel-fill">
            <div class="panel-head">
              <h2 class="panel-title">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 18V9M9.5 18V5M15 18v-6M20.5 18v-9" stroke-linecap="round" /></svg>
                {{ t('home.trendTitle') }}
              </h2>
              <div class="tabs" style="margin-left: auto">
                <button v-for="r in (['24h', '7d', '30d'] as const)" :key="r" class="tab" :class="{ active: trendRange === r }" @click="setRange(r)">
                  {{ r }}
                </button>
              </div>
            </div>
            <div class="panel-grow">
              <BaseChart :option="chartOption" height="100%" :label="t('home.chartLabel')" />
            </div>
            <p class="chart-note">{{ trend ? t('note.trend') : t('home.chartUnavailable') }}</p>
          </div>
        </div>
        <div class="col-4">
          <div class="panel panel-fill">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('home.newProjects') }}</h2>
              <RouterLink class="panel-more" to="/projects?sort=new">{{ t('home.moreProjects') }}</RouterLink>
            </div>
            <div class="panel-body list-fill" style="display: grid; gap: 10px; align-content: start">
              <RouterLink
                v-for="project in data.new_projects"
                :key="project.slug"
                :to="`/projects/${project.slug}`"
                style="display: flex; gap: 10px; align-items: center; min-width: 0; overflow: hidden"
              >
                <SourceAvatar :src="project.avatar_url" :name="project.name" />
                <span style="min-width: 0; flex: 1">
                  <span style="display: block; font-size: 13px; font-weight: 550; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">{{ project.name }}</span>
                  <span style="display: block; font-size: 11.5px; color: var(--muted-dim); white-space: nowrap; overflow: hidden; text-overflow: ellipsis">{{ project.one_liner_zh || project.owner }}</span>
                </span>
                <span class="rank-metric" style="font-size: 12px">★ {{ formatCompact(project.stars) }}</span>
              </RouterLink>
              <p v-if="!data.new_projects.length" class="state" style="padding: 20px">{{ t('home.emptyNew') }}</p>
            </div>
          </div>
        </div>
        <div class="col-4">
          <div class="panel panel-fill">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('home.timeline') }}</h2>
              <RouterLink class="panel-more" to="/daily">{{ t('home.moreTimeline') }}</RouterLink>
            </div>
            <ol style="list-style: none; margin: 0; padding: 14px 16px; display: grid; gap: 14px">
              <li v-for="item in timelineTop" :key="item.slug" style="display: flex; gap: 10px">
                <span aria-hidden="true" style="width: 7px; height: 7px; border-radius: 50%; background: var(--accent); margin-top: 7px; flex: none"></span>
                <span style="min-width: 0">
                  <RouterLink :to="`/intelligence/${item.slug}`" style="font-size: 12.5px; display: block; line-height: 1.45">{{ item.title }}</RouterLink>
                  <span style="font-size: 11px; color: var(--muted-dim)">{{ relativeTime(item.published_at) }} · {{ categoryName(item.category) }}</span>
                </span>
              </li>
              <li v-if="!data.timeline.length" class="state" style="padding: 16px">{{ t('home.emptyTimeline') }}</li>
            </ol>
          </div>
        </div>
      </section>

      <section class="grid grid-12" style="margin-top: var(--gap)">
        <div class="col-6">
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('home.agentBoard') }}</h2>
              <RouterLink class="panel-more" to="/agents">{{ t('home.moreAgents') }}</RouterLink>
            </div>
            <div class="panel-body" style="display: grid; gap: 10px">
              <RouterLink v-for="agent in data.agent_moves" :key="agent.slug" :to="`/agents/${agent.slug}`" style="display: flex; align-items: center; gap: 10px">
                <SourceAvatar :src="agent.avatar_url" :name="agent.name" />
                <span style="min-width: 0; flex: 1">
                  <span style="display: block; font-size: 13px">{{ agent.name }}</span>
                  <span style="display: block; font-size: 11.5px; color: var(--muted-dim); white-space: nowrap; overflow: hidden; text-overflow: ellipsis">{{ agent.one_liner_zh || agent.description_zh }}</span>
                </span>
                <span class="rank-metric" style="font-size: 12px">★ {{ formatCompact(agent.stars) }}</span>
              </RouterLink>
              <p v-if="!data.agent_moves.length" class="state" style="padding: 20px">{{ t('home.emptyAgent') }}</p>
            </div>
          </div>
        </div>
        <div class="col-6">
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('home.modelBoard') }}</h2>
              <RouterLink class="panel-more" to="/models">{{ t('home.moreModels') }}</RouterLink>
            </div>
            <div class="panel-body" style="display: grid; gap: 10px">
              <RouterLink v-for="model in data.model_moves" :key="model.slug" :to="`/models/${model.slug}`" style="display: flex; align-items: center; gap: 10px">
                <SourceAvatar :src="model.avatar_url" :name="model.display_name" />
                <span style="min-width: 0; flex: 1">
                  <span style="display: block; font-size: 13px">{{ model.display_name }}</span>
                  <span style="display: block; font-size: 11.5px; color: var(--muted-dim)">{{ model.provider }}</span>
                </span>
                <span class="rank-metric" style="font-size: 12px">{{ formatCompact(model.likes) }} ♥</span>
              </RouterLink>
              <p v-if="!data.model_moves.length" class="state" style="padding: 20px">{{ t('home.emptyModel') }}</p>
            </div>
          </div>
        </div>
      </section>

      <section style="margin-top: var(--gap)">
        <div class="panel">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('home.topicBoard') }}</h2>
            <RouterLink class="panel-more" to="/topics">{{ t('home.moreTopics') }}</RouterLink>
          </div>
          <div class="panel-body">
            <TopicGrid :topics="hotTopics" dense />
            <p v-if="!hotTopics.length" class="state">{{ t('home.emptyTopics') }}</p>
          </div>
        </div>
      </section>

      <section style="margin-top: var(--gap)">
        <div class="panel">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('home.hotProjects') }}</h2>
            <RouterLink class="panel-more" to="/projects">{{ t('home.viewAll') }}</RouterLink>
          </div>
          <div class="panel-body">
            <div class="card-grid">
              <ProjectCard v-for="project in data.trending_projects" :key="project.slug" :project="project" @compare="addToCompare" />
            </div>
          </div>
        </div>
      </section>

    </template>
  </div>
</template>

<style scoped>
/* Heat shimmer: only ranks 1-3 carry it, and only over the metric/delta stack.
   The sweep moves background-position, so no box geometry is animated. */
.rank-heat {
  position: relative;
}

.rank-hot .rank-heat::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: 1px;
  height: 1px;
  background: linear-gradient(90deg, transparent, color-mix(in srgb, var(--accent) 60%, transparent), transparent);
  background-size: 60% 100%;
  background-repeat: no-repeat;
  opacity: 0.8;
  animation: rank-shimmer 3.6s linear infinite;
  pointer-events: none;
}

@keyframes rank-shimmer {
  from {
    background-position: -60% 0;
  }
  to {
    background-position: 160% 0;
  }
}

/* Tab change: the old list fades out first (out-in), then rows slide in on a
   40ms stagger carried by each row's inline animation-delay. The wrapper
   animation is what Vue measures for the enter duration. */
.rank-swap-leave-active {
  transition: opacity 0.14s ease;
}

.rank-swap-leave-to {
  opacity: 0;
}

.rank-swap-enter-active {
  animation: rank-group-in 0.5s ease both;
}

.rank-swap-enter-active .rank-row {
  animation: rank-row-in 0.26s cubic-bezier(0.2, 0.7, 0.3, 1) both;
}

@keyframes rank-group-in {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes rank-row-in {
  from {
    opacity: 0;
    transform: translateX(8px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .rank-hot .rank-heat::after {
    animation: none;
    opacity: 0;
  }

  .rank-swap-leave-active {
    transition: none;
  }

  .rank-swap-enter-active {
    animation: none;
  }

  .rank-swap-enter-active .rank-row {
    animation: none;
  }
}
</style>
