<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { RankingData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatCompact, formatDate, formatDelta, shortWindow } from '@/utils/format'
import SourceAvatar from '@/components/SourceAvatar.vue'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const error = ref<string | null>(null)
const rankings = ref<RankingData[]>([])
const active = ref<string>(String(route.query.type ?? ''))

const tabs = computed(() => rankings.value.map((r) => ({ key: r.key, name: r.name })))
const current = computed<RankingData | undefined>(
  () => rankings.value.find((r) => r.key === active.value) ?? rankings.value[0],
)

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await api.rankings()
    rankings.value = res.data
    if (!active.value && res.data[0]) active.value = res.data[0].key
    if (!res.data.length) error.value = null
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载榜单失败'
  } finally {
    loading.value = false
  }
}

function select(key: string) {
  active.value = key
  router.replace({ query: { type: key } })
}

watch(
  () => route.query.type,
  (value) => {
    if (value) active.value = String(value)
  },
)

onMounted(load)
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">排行榜</h1>
        <p class="page-sub">基于真实采集数据的榜单 · 每个榜单标注窗口、算法版本与候选覆盖范围</p>
      </div>
    </header>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState
      v-else-if="!rankings.length"
      state="empty"
      title="暂无榜单快照"
      message="榜单由定时任务计算，采集与排名完成后会自动出现在这里。"
    />
    <template v-else>
      <div class="tabs" role="tablist" style="margin-bottom: 16px">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          class="tab"
          :class="{ active: active === tab.key }"
          role="tab"
          :aria-selected="active === tab.key"
          @click="select(tab.key)"
        >
          {{ tab.name }}
        </button>
      </div>

      <div v-if="current" class="grid grid-12">
        <div class="col-8">
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title">{{ current.name }}</h2>
              <span class="chip" style="margin-left: auto">{{ shortWindow(current.window_key) }}窗口</span>
              <span class="chip">算法 {{ current.methodology_version }}</span>
            </div>
            <div class="table-wrap">
              <table class="table">
                <thead>
                  <tr>
                    <th style="width: 44px">#</th>
                    <th>名称</th>
                    <th>说明</th>
                    <th class="num">{{ current.entity_type === 'project' ? 'Star' : '关注分' }}</th>
                    <th class="num">变化</th>
                    <th class="num">得分</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="entry in current.entries" :key="`${entry.entity_type}-${entry.slug}`">
                    <td class="num" style="text-align: left">{{ entry.rank }}</td>
                    <td>
                      <RouterLink
                        :to="`/${entry.entity_type === 'project' ? 'projects' : entry.entity_type === 'agent' ? 'agents' : 'models'}/${entry.slug}`"
                        style="display: flex; align-items: center; gap: 8px"
                      >
                        <SourceAvatar :src="entry.avatar_url" :name="entry.name" :size="26" />
                        <span style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis">{{ entry.name }}</span>
                      </RouterLink>
                    </td>
                    <td style="color: var(--muted); font-size: 12px; max-width: 240px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap">
                      {{ entry.subtitle || '—' }}
                    </td>
                    <td class="num">{{ entry.metric_label === 'Star' ? formatCompact(entry.metric_value) : entry.metric_value?.toFixed(1) ?? '—' }}</td>
                    <td class="num" :style="{ color: entry.trend === 'up' ? 'var(--success)' : entry.trend === 'down' ? 'var(--error)' : 'var(--muted-dim)' }">
                      {{ entry.delta ? formatDelta(entry.delta) : '—' }}
                    </td>
                    <td class="num">{{ entry.score.toFixed(1) }}</td>
                  </tr>
                  <tr v-if="!current.entries.length">
                    <td colspan="6">
                      <DataState state="empty" title="该榜单暂无候选" message="候选集为空或指标不足，不会展示虚构排名。" />
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p class="chart-note">{{ current.coverage_note }}</p>
          </div>
        </div>

        <div class="col-4">
          <div class="panel">
            <div class="panel-head"><h2 class="panel-title">算法与口径</h2></div>
            <div class="panel-body">
              <p style="font-size: 12.5px; color: var(--muted); line-height: 1.7">
                {{ current.description || '该榜单按 RANKING_ALGORITHM.md 定义的可解释指标计算。' }}
              </p>
              <dl class="kv" style="margin-top: 14px">
                <dt>统计窗口</dt>
                <dd>{{ shortWindow(current.window_key) }}（{{ formatDate(current.window_start) }} → {{ formatDate(current.window_end) }}）</dd>
                <dt>计算时间</dt>
                <dd>{{ formatDate(current.calculated_at, true) }}</dd>
                <dt>算法版本</dt>
                <dd>{{ current.methodology_version }}</dd>
                <dt>实体类型</dt>
                <dd>{{ current.entity_type }}</dd>
              </dl>
              <h3 style="font-size: 12.5px; margin: 16px 0 6px">权重</h3>
              <ul style="margin: 0; padding-left: 16px; font-size: 12px; color: var(--muted); display: grid; gap: 4px">
                <li v-for="(weight, key) in current.weights" :key="key">{{ key }} · {{ Math.round(Number(weight) * 100) }}%</li>
              </ul>
              <p style="font-size: 11.5px; color: var(--muted-dim); margin-top: 14px">
                每项指标先在同一候选集内计算百分位（长尾指标取 log1p），再加权；缺失指标从权重中剔除后重新归一化，不当作 0 分。
              </p>
            </div>
          </div>
          <div class="panel" style="margin-top: var(--gap)">
            <div class="panel-head"><h2 class="panel-title">口径提示</h2></div>
            <div class="panel-body" style="font-size: 12.5px; color: var(--muted); display: grid; gap: 8px">
              <p>Agent 榜单为社区关注度，不是能力评测。</p>
              <p>模型榜单不跨 benchmark 混合；SWE-bench 结果请在模型详情页查看，并注意 agent 配置版本。</p>
              <p>Star 增量来自本平台快照差值或来源页面自报数值。</p>
            </div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>
