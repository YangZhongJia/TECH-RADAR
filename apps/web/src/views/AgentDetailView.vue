<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { AgentData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatCompact, formatDate, formatNumber } from '@/utils/format'
import SourceAvatar from '@/components/SourceAvatar.vue'

const route = useRoute()

const agent = ref<AgentData | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)
const hasProject = ref(false)

const categoryLabels: Record<string, string> = {
  coding: '编程',
  browser: '浏览器',
  desktop: '桌面',
  research: '研究',
  workflow: '工作流',
}

const agentTypeLabels: Record<string, string> = {
  'coding-agent': '编程 Agent',
  'browser-agent': '浏览器 Agent',
  'desktop-agent': '桌面 Agent',
  'research-agent': '研究 Agent',
  'workflow-agent': '工作流 Agent',
}

function categoryLabel(key: string): string {
  return categoryLabels[key] ?? key
}

function agentTypeLabel(key: string): string {
  return agentTypeLabels[key] ?? key
}

const slug = computed(() => (typeof route.params.slug === 'string' ? route.params.slug : ''))

const heatText = computed(() => {
  const score = agent.value?.heat_score
  if (score === null || score === undefined) return '—'
  return Number.isInteger(score) ? formatNumber(score) : score.toFixed(1)
})

async function checkProject(slugValue: string, seq: number) {
  hasProject.value = false
  try {
    const res = await api.projects({ page_size: 100 })
    if (seq !== requestSeq) return
    hasProject.value = res.data.some((project) => project.slug === slugValue)
  } catch {
    if (seq === requestSeq) hasProject.value = false
  }
}

let requestSeq = 0

async function load() {
  const slugValue = slug.value
  const seq = ++requestSeq
  loading.value = true
  error.value = null
  agent.value = null
  hasProject.value = false
  if (!slugValue) {
    loading.value = false
    error.value = '缺少 Agent 标识'
    return
  }
  try {
    const res = await api.agent(slugValue)
    if (seq !== requestSeq) return
    agent.value = res.data
    void checkProject(slugValue, seq)
  } catch (err) {
    if (seq !== requestSeq) return
    error.value = err instanceof ApiError ? err.message : '加载 Agent 详情失败'
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

watch(slug, () => void load(), { immediate: true })
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <RouterLink class="panel-more" to="/agents" style="margin-left: 0">← 返回 Agent 目录</RouterLink>
      </div>
    </div>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState v-else-if="!agent" state="empty" title="Agent 不存在" message="请返回目录选择其他 Agent。" />
    <template v-else>
      <div class="detail-hero">
        <div style="display: grid; gap: var(--gap); min-width: 0">
          <section class="panel">
            <div class="panel-body" style="display: flex; gap: 14px; align-items: flex-start">
              <SourceAvatar :src="agent.avatar_url" :name="agent.name" :size="52" />
              <div style="min-width: 0; flex: 1">
                <h1 class="detail-title">{{ agent.name }}</h1>
                <p class="page-sub">{{ agent.one_liner_zh || '来源未提供一句话简介' }}</p>
                <div class="detail-meta">
                  <span class="chip accent">{{ categoryLabel(agent.category) }}</span>
                  <span class="chip">{{ agentTypeLabel(agent.agent_type) }}</span>
                  <span class="chip" :class="agent.open_source ? 'success' : ''">{{ agent.open_source ? '开源' : '闭源' }}</span>
                  <span v-for="tag in agent.tags" :key="tag" class="chip">{{ tag }}</span>
                </div>
                <div style="display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px">
                  <a
                    v-if="agent.repository_url"
                    class="btn btn-ghost btn-sm"
                    :href="agent.repository_url"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    仓库主页 ↗
                  </a>
                  <a
                    v-if="agent.official_url"
                    class="btn btn-ghost btn-sm"
                    :href="agent.official_url"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    官方网站 ↗
                  </a>
                  <RouterLink v-if="hasProject" class="btn btn-primary btn-sm" :to="`/projects/${agent.slug}`">
                    查看项目指标与快照
                  </RouterLink>
                </div>
              </div>
            </div>
          </section>

          <section class="panel">
            <div class="panel-head">
              <h2 class="panel-title">简介</h2>
            </div>
            <div class="panel-body prose">
              <p>{{ agent.description_zh || agent.one_liner_zh || '来源未提供简介。' }}</p>
              <p v-if="agent.tags.length" style="display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px">
                <span v-for="tag in agent.tags" :key="tag" class="chip">{{ tag }}</span>
              </p>
              <p style="font-size: 11.5px; color: var(--muted-dim); margin-top: 12px">
                以上简介来自来源仓库描述，未做实测；能力与适用性请以仓库文档为准。
              </p>
            </div>
          </section>

          <p class="chart-note" style="padding: 0">
            Star 与热度为公开来源的社区关注度指标，随采集时间变化，不代表 Agent 的实际能力或适用性。仓库与官网链接均由来源提供，请以原始页面为准。
          </p>
        </div>

        <aside class="panel" style="height: fit-content">
          <div class="panel-head">
            <h2 class="panel-title">关键指标</h2>
          </div>
          <div class="panel-body">
            <dl class="kv">
              <dt>热度</dt>
              <dd style="font-family: var(--font-mono)">{{ heatText }}</dd>
              <dt>底层模型</dt>
              <dd>{{ agent.underlying_model || '未标注' }}</dd>
              <dt>类别</dt>
              <dd>{{ categoryLabel(agent.category) }}</dd>
              <dt>类型</dt>
              <dd>{{ agentTypeLabel(agent.agent_type) }}</dd>
              <dt>开源状态</dt>
              <dd>{{ agent.open_source ? '开源' : '闭源' }}</dd>
              <dt>Star</dt>
              <dd style="font-family: var(--font-mono)">★ {{ formatCompact(agent.stars) }}</dd>
              <dt>首次收录</dt>
              <dd style="font-family: var(--font-sans)">{{ agent.first_seen_at ? formatDate(agent.first_seen_at) : '—' }}</dd>
              <dt>最近采集</dt>
              <dd style="font-family: var(--font-sans)">{{ agent.last_seen_at ? formatDate(agent.last_seen_at, true) : '—' }}</dd>
            </dl>
          </div>
        </aside>
      </div>
    </template>
  </div>
</template>
