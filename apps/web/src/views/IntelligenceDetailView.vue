<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { IntelligenceDetailData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import InlineMarkdown from '@/components/InlineMarkdown.vue'
import { categoryName, formatDate, relativeTime } from '@/utils/format'
import { t } from '@/utils/i18n'

interface Block {
  kind: 'h2' | 'p' | 'ul'
  text?: string
  items?: string[]
}

const route = useRoute()
const loading = ref(true)
const error = ref<string | null>(null)
const notFound = ref(false)
const item = ref<IntelligenceDetailData | null>(null)

const slug = computed(() => String(route.params.slug ?? ''))

const itemTypeLabels: Record<string, string> = {
  project: 'intelType.project',
  discussion: 'intelType.discussion',
  paper: 'intelType.paper',
  model: 'intelType.model',
  agent: 'intelType.agent',
  tool: 'intelType.tool',
  release: 'intelType.release',
}

function itemTypeLabel(type: string): string {
  return itemTypeLabels[type] ? t(itemTypeLabels[type]) : type
}

const blocks = computed<Block[]>(() => {
  const text = item.value?.body_md
  if (!text) return []
  const result: Block[] = []
  let bullets: string[] = []
  const flush = () => {
    if (bullets.length) {
      result.push({ kind: 'ul', items: bullets })
      bullets = []
    }
  }
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim()
    if (!line) {
      flush()
      continue
    }
    const heading = line.match(/^#{2,3}\s+(.+)$/)
    if (heading) {
      flush()
      result.push({ kind: 'h2', text: heading[1] })
      continue
    }
    const bullet = line.match(/^[-*]\s+(.+)$/)
    if (bullet) {
      bullets.push(bullet[1])
      continue
    }
    flush()
    result.push({ kind: 'p', text: line })
  }
  flush()
  return result
})

const confidenceText = computed(() => {
  const value = item.value?.confidence
  return value === null || value === undefined ? null : `${Math.round(value * 100)}%`
})

async function load() {
  loading.value = true
  error.value = null
  notFound.value = false
  item.value = null
  try {
    const res = await api.intelligenceItem(slug.value)
    item.value = res.data
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      notFound.value = true
    } else {
      error.value = err instanceof ApiError ? err.message : t('intel.loadFailed')
    }
  } finally {
    loading.value = false
  }
}

watch(() => route.params.slug, load, { immediate: true })
</script>

<template>
  <div class="page">
    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState
      v-else-if="notFound || !item"
      state="empty"
      :title="t('intel.notFoundTitle')"
      :message="t('intel.notFoundPrefix') + slug + t('intel.notFoundSuffix')"
    />

    <template v-else>
      <div class="detail-hero">
        <div>
          <h1 class="detail-title">{{ item.title }}</h1>
          <div class="detail-meta">
            <span class="chip accent">{{ categoryName(item.category) }}</span>
            <span class="chip">{{ itemTypeLabel(item.item_type) }}</span>
            <span v-if="item.ai_generated" class="chip warning">{{ t('daily.aiGenerated') }}</span>
            <span v-if="confidenceText" class="chip">{{ t('intel.confidence') }} {{ confidenceText }}</span>
            <RouterLink v-if="item.entity_slug" class="chip accent" :to="`/projects/${item.entity_slug}`">
              {{ t('intel.viewLinkedProject') }}
            </RouterLink>
          </div>

          <div v-if="item.summary" class="panel" style="margin-top: var(--gap)">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('intel.summary') }}</h2>
              <span class="panel-more">{{ relativeTime(item.source_published_at || item.collected_at) }}</span>
            </div>
            <div class="panel-body">
              <p class="prose" style="margin: 0">{{ item.summary }}</p>
            </div>
          </div>

          <div class="panel" style="margin-top: var(--gap)">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('intel.body') }}</h2>
              <span v-if="item.ai_generated" class="panel-more">{{ t('intel.aiDraftNote') }}</span>
            </div>
            <div class="panel-body">
              <DataState
                v-if="!blocks.length"
                state="empty"
                :title="t('intel.emptyBodyTitle')"
                :message="t('intel.emptyBodyMessage')"
              />
              <div v-else class="prose">
                <template v-for="(block, index) in blocks" :key="index">
                  <h2 v-if="block.kind === 'h2'">{{ block.text }}</h2>
                  <ul v-else-if="block.kind === 'ul'">
                    <li v-for="(line, lineIndex) in block.items" :key="lineIndex"><InlineMarkdown :text="line" /></li>
                  </ul>
                  <p v-else><InlineMarkdown :text="block.text ?? ''" /></p>
                </template>
              </div>
            </div>
          </div>

          <div v-if="item.why_it_matters" class="panel" style="margin-top: var(--gap)">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('intel.whyMatters') }}</h2>
            </div>
            <div class="panel-body">
              <p class="prose" style="margin: 0">{{ item.why_it_matters }}</p>
            </div>
          </div>

          <div class="panel" style="margin-top: var(--gap)">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('intel.sources') }}</h2>
              <span class="panel-more">{{ item.source_refs.length }} {{ t('common.items') }}</span>
            </div>
            <DataState
              v-if="!item.source_refs.length"
              state="empty"
              :title="t('intel.emptySourcesTitle')"
              :message="t('intel.emptySourcesMessage')"
            />
            <div v-else class="panel-body" style="padding-top: 4px">
              <div v-for="(ref, index) in item.source_refs" :key="`${ref.url}-${index}`" class="evidence">
                <a :href="ref.url" target="_blank" rel="noopener noreferrer">{{ ref.name }}</a>
                <div style="margin-top: 2px; font-size: 11.5px; color: var(--muted-dim); overflow-wrap: anywhere">
                  {{ ref.url }}
                </div>
                <div v-if="ref.observed_at" style="font-size: 11.5px; color: var(--muted-dim)">
                  {{ t('intel.observedAt') }} {{ formatDate(ref.observed_at, true) }} (Asia/Shanghai)
                </div>
              </div>
            </div>
          </div>

          <div class="panel" style="margin-top: var(--gap)">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('intel.timeTrust') }}</h2>
            </div>
            <div class="panel-body">
              <dl class="kv">
                <dt>{{ t('intel.sourceEventTime') }}</dt>
                <dd>{{ formatDate(item.source_published_at, true) }}</dd>
                <dt>{{ t('intel.collectedTime') }}</dt>
                <dd>{{ formatDate(item.collected_at, true) }}</dd>
              </dl>
              <p class="prose" style="margin: 12px 0 0; font-size: 12.5px">
                <code>source_published_at</code> {{ t('intel.trustA') }}<code>collected_at</code> {{ t('intel.trustB') }}
              </p>
            </div>
          </div>
        </div>

        <aside>
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('intel.collectionInfo') }}</h2>
            </div>
            <div class="panel-body">
              <dl class="kv">
                <dt>{{ t('intel.category') }}</dt>
                <dd>{{ categoryName(item.category) }}</dd>
                <dt>{{ t('agent.type') }}</dt>
                <dd>{{ itemTypeLabel(item.item_type) }}</dd>
                <dt>{{ t('intel.publishStatus') }}</dt>
                <dd>{{ item.published_at ? t('daily.statusPublished') : t('intel.noPublishTime') }}</dd>
                <dt>{{ t('intel.publishTime') }}</dt>
                <dd>{{ formatDate(item.published_at, true) }}</dd>
                <dt>{{ t('intel.sourceTime') }}</dt>
                <dd>{{ formatDate(item.source_published_at, true) }}</dd>
                <dt>{{ t('intel.collectedAt') }}</dt>
                <dd>{{ formatDate(item.collected_at, true) }}</dd>
                <dt>{{ t('intel.confidence') }}</dt>
                <dd>{{ confidenceText ?? t('intel.sourceMissing') }}</dd>
                <dt>{{ t('intel.tags') }}</dt>
                <dd v-if="item.tags.length" style="display: flex; flex-wrap: wrap; gap: 4px">
                  <span v-for="tag in item.tags" :key="tag" class="chip">{{ tag }}</span>
                </dd>
                <dd v-else>{{ t('common.unlabeled') }}</dd>
                <dt>{{ t('intel.slug') }}</dt>
                <dd style="overflow-wrap: anywhere">{{ item.slug }}</dd>
              </dl>
            </div>
          </div>
        </aside>
      </div>
    </template>
  </div>
</template>
