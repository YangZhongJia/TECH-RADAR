<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { IntelligenceDetailData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import InlineMarkdown from '@/components/InlineMarkdown.vue'
import { categoryName, formatDate, relativeTime } from '@/utils/format'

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
  project: '项目',
  discussion: '讨论',
  paper: '论文',
  model: '模型',
  agent: 'Agent',
  tool: '工具',
  release: '发布',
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
      error.value = err instanceof ApiError ? err.message : '加载情报详情失败'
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
      title="未找到该情报"
      :message="`slug 为「${slug}」的情报不存在，或尚未通过审核发布。`"
    />

    <template v-else>
      <div class="detail-hero">
        <div>
          <h1 class="detail-title">{{ item.title }}</h1>
          <div class="detail-meta">
            <span class="chip accent">{{ categoryName(item.category) }}</span>
            <span class="chip">{{ itemTypeLabels[item.item_type] ?? item.item_type }}</span>
            <span v-if="item.ai_generated" class="chip warning">AI 整理</span>
            <span v-if="confidenceText" class="chip">置信度 {{ confidenceText }}</span>
            <RouterLink v-if="item.entity_slug" class="chip accent" :to="`/projects/${item.entity_slug}`">
              查看关联项目
            </RouterLink>
          </div>

          <div class="panel" style="margin-top: var(--gap)">
            <div class="panel-head">
              <h2 class="panel-title">摘要</h2>
              <span class="panel-more">{{ relativeTime(item.source_published_at || item.collected_at) }}</span>
            </div>
            <div class="panel-body">
              <p class="prose" style="margin: 0">{{ item.summary }}</p>
            </div>
          </div>

          <div class="panel" style="margin-top: var(--gap)">
            <div class="panel-head">
              <h2 class="panel-title">正文</h2>
              <span v-if="item.ai_generated" class="panel-more">AI 草稿，经人工审核后发布</span>
            </div>
            <div class="panel-body">
              <DataState
                v-if="!blocks.length"
                state="empty"
                title="暂无正文"
                message="本条情报只包含摘要与来源引用，未提供结构化正文。"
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
              <h2 class="panel-title">为何值得关注</h2>
            </div>
            <div class="panel-body">
              <p class="prose" style="margin: 0">{{ item.why_it_matters }}</p>
            </div>
          </div>

          <div class="panel" style="margin-top: var(--gap)">
            <div class="panel-head">
              <h2 class="panel-title">来源引用</h2>
              <span class="panel-more">{{ item.source_refs.length }} 条</span>
            </div>
            <DataState
              v-if="!item.source_refs.length"
              state="empty"
              title="暂无来源引用"
              message="该条目未附带可核验的公开来源链接，请谨慎参考。"
            />
            <div v-else class="panel-body" style="padding-top: 4px">
              <div v-for="(ref, index) in item.source_refs" :key="`${ref.url}-${index}`" class="evidence">
                <a :href="ref.url" target="_blank" rel="noopener noreferrer">{{ ref.name }}</a>
                <div style="margin-top: 2px; font-size: 11.5px; color: var(--muted-dim); overflow-wrap: anywhere">
                  {{ ref.url }}
                </div>
                <div v-if="ref.observed_at" style="font-size: 11.5px; color: var(--muted-dim)">
                  观测于 {{ formatDate(ref.observed_at, true) }}（Asia/Shanghai）
                </div>
              </div>
            </div>
          </div>

          <div class="panel" style="margin-top: var(--gap)">
            <div class="panel-head">
              <h2 class="panel-title">时间与信任说明</h2>
            </div>
            <div class="panel-body">
              <dl class="kv">
                <dt>来源事件时间</dt>
                <dd>{{ formatDate(item.source_published_at, true) }}</dd>
                <dt>平台采集时间</dt>
                <dd>{{ formatDate(item.collected_at, true) }}</dd>
              </dl>
              <p class="prose" style="margin: 12px 0 0; font-size: 12.5px">
                <code>source_published_at</code> 是来源方发布该事件的时间，<code>collected_at</code>
                是本平台抓取并入库的时间，二者含义不同，可能相差数小时甚至数天。判断内容新鲜度请以来源事件时间为准；
                本平台采集时间只表示「我们何时看到它」。若来源未提供可靠发布时间，该字段会留空，平台不自行推断。
              </p>
            </div>
          </div>
        </div>

        <aside>
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title">采集信息</h2>
            </div>
            <div class="panel-body">
              <dl class="kv">
                <dt>分类</dt>
                <dd>{{ categoryName(item.category) }}</dd>
                <dt>类型</dt>
                <dd>{{ itemTypeLabels[item.item_type] ?? item.item_type }}</dd>
                <dt>发布状态</dt>
                <dd>{{ item.published_at ? '已发布' : '尚未标注发布时间' }}</dd>
                <dt>发布时间</dt>
                <dd>{{ formatDate(item.published_at, true) }}</dd>
                <dt>来源时间</dt>
                <dd>{{ formatDate(item.source_published_at, true) }}</dd>
                <dt>采集时间</dt>
                <dd>{{ formatDate(item.collected_at, true) }}</dd>
                <dt>置信度</dt>
                <dd>{{ confidenceText ?? '来源未提供' }}</dd>
                <dt>标签</dt>
                <dd v-if="item.tags.length" style="display: flex; flex-wrap: wrap; gap: 4px">
                  <span v-for="tag in item.tags" :key="tag" class="chip">{{ tag }}</span>
                </dd>
                <dd v-else>未标注</dd>
                <dt>条目标识</dt>
                <dd style="overflow-wrap: anywhere">{{ item.slug }}</dd>
              </dl>
            </div>
          </div>
        </aside>
      </div>
    </template>
  </div>
</template>
