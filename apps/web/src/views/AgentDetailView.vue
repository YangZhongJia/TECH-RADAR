<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { AgentData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatCompact, formatDate, formatNumber } from '@/utils/format'
import SourceAvatar from '@/components/SourceAvatar.vue'
import { t } from '@/utils/i18n'

const route = useRoute()

const agent = ref<AgentData | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)
const hasProject = ref(false)

const categoryLabels: Record<string, string> = {
  coding: 'agents.catCoding',
  browser: 'agents.catBrowser',
  desktop: 'agents.catDesktop',
  research: 'agents.catResearch',
  workflow: 'agents.catWorkflow',
}

const agentTypeLabels: Record<string, string> = {
  'coding-agent': 'agents.typeCoding',
  'browser-agent': 'agents.typeBrowser',
  'desktop-agent': 'agents.typeDesktop',
  'research-agent': 'agents.typeResearch',
  'workflow-agent': 'agents.typeWorkflow',
}

function categoryLabel(key: string): string {
  return categoryLabels[key] ? t(categoryLabels[key]) : key
}

function agentTypeLabel(key: string): string {
  return agentTypeLabels[key] ? t(agentTypeLabels[key]) : key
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
    error.value = t('agent.missingSlug')
    return
  }
  try {
    const res = await api.agent(slugValue)
    if (seq !== requestSeq) return
    agent.value = res.data
    void checkProject(slugValue, seq)
  } catch (err) {
    if (seq !== requestSeq) return
    error.value = err instanceof ApiError ? err.message : t('agent.loadFailed')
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
        <RouterLink class="panel-more" to="/agents" style="margin-left: 0">{{ t('agent.back') }}</RouterLink>
      </div>
    </div>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState v-else-if="!agent" state="empty" :title="t('agent.notFoundTitle')" :message="t('agent.notFoundMessage')" />
    <template v-else>
      <div class="detail-hero">
        <div style="display: grid; gap: var(--gap); min-width: 0">
          <section class="panel">
            <div class="panel-body" style="display: flex; gap: 14px; align-items: flex-start">
              <SourceAvatar :src="agent.avatar_url" :name="agent.name" :size="52" />
              <div style="min-width: 0; flex: 1">
                <h1 class="detail-title">{{ agent.name }}</h1>
                <p class="page-sub">{{ agent.one_liner_zh || t('agent.noOneLiner') }}</p>
                <div class="detail-meta">
                  <span class="chip accent">{{ categoryLabel(agent.category) }}</span>
                  <span class="chip">{{ agentTypeLabel(agent.agent_type) }}</span>
                  <span class="chip" :class="agent.open_source ? 'success' : ''">{{ agent.open_source ? t('agents.openSource') : t('agents.closedSource') }}</span>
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
                    {{ t('agent.repoHome') }}
                  </a>
                  <a
                    v-if="agent.official_url"
                    class="btn btn-ghost btn-sm"
                    :href="agent.official_url"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {{ t('agent.officialSite') }}
                  </a>
                  <RouterLink v-if="hasProject" class="btn btn-primary btn-sm" :to="`/projects/${agent.slug}`">
                    {{ t('agent.viewProject') }}
                  </RouterLink>
                </div>
              </div>
            </div>
          </section>

          <section class="panel">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('agent.intro') }}</h2>
            </div>
            <div class="panel-body prose">
              <p>{{ agent.description_zh || agent.one_liner_zh || t('agent.noDescription') }}</p>
              <p v-if="agent.tags.length" style="display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px">
                <span v-for="tag in agent.tags" :key="tag" class="chip">{{ tag }}</span>
              </p>
            </div>
          </section>

        </div>

        <aside class="panel" style="height: fit-content">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('agent.keyMetrics') }}</h2>
          </div>
          <div class="panel-body">
            <dl class="kv">
              <dt>{{ t('agent.heat') }}</dt>
              <dd style="font-family: var(--font-mono)">{{ heatText }}</dd>
              <dt>{{ t('agent.underlyingModel') }}</dt>
              <dd>{{ agent.underlying_model || t('common.unlabeled') }}</dd>
              <dt>{{ t('agent.category') }}</dt>
              <dd>{{ categoryLabel(agent.category) }}</dd>
              <dt>{{ t('agent.type') }}</dt>
              <dd>{{ agentTypeLabel(agent.agent_type) }}</dd>
              <dt>{{ t('agent.openSourceStatus') }}</dt>
              <dd>{{ agent.open_source ? t('agents.openSource') : t('agents.closedSource') }}</dd>
              <dt>Star</dt>
              <dd style="font-family: var(--font-mono)">★ {{ formatCompact(agent.stars) }}</dd>
              <dt>{{ t('agent.firstSeen') }}</dt>
              <dd style="font-family: var(--font-sans)">{{ agent.first_seen_at ? formatDate(agent.first_seen_at) : '—' }}</dd>
              <dt>{{ t('agent.lastCollected') }}</dt>
              <dd style="font-family: var(--font-sans)">{{ agent.last_seen_at ? formatDate(agent.last_seen_at, true) : '—' }}</dd>
            </dl>
          </div>
        </aside>
      </div>
    </template>
  </div>
</template>
