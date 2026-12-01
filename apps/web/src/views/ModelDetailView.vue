<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { ModelDetailData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatCompact, formatDate, formatNumber } from '@/utils/format'
import SourceAvatar from '@/components/SourceAvatar.vue'

const route = useRoute()

const model = ref<ModelDetailData | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)

const slug = computed(() => (typeof route.params.slug === 'string' ? route.params.slug : ''))

const categoryLabels: Record<string, string> = {
  general: '通用',
  text_generation: '文本生成',
  text_embedding: '文本嵌入',
  image_generation: '图像生成',
  multimodal: '多模态',
  code: '代码',
  'text-generation': '文本生成',
  'image-text-to-text': '图文理解',
  'text-to-image': '文生图',
  'automatic-speech-recognition': '语音识别',
  'feature-extraction': '特征提取',
  'text-to-speech': '语音合成',
  'image-classification': '图像分类',
  'question-answering': '问答',
}

function categoryLabel(key: string): string {
  return categoryLabels[key] ?? key
}

const distinctVersions = computed(() => {
  const versions = new Set((model.value?.results ?? []).map((item) => item.model_version))
  return versions.size
})

const hasMultipleVersions = computed(() => distinctVersions.value > 1)

function formatScore(score: number): string {
  return Number.isInteger(score) ? formatNumber(score) : score.toFixed(1)
}

function rankText(rank: number | null): string {
  return rank === null ? '—' : `#${rank}`
}

async function load() {
  const slugValue = slug.value
  loading.value = true
  error.value = null
  model.value = null
  if (!slugValue) {
    loading.value = false
    error.value = '缺少模型标识'
    return
  }
  try {
    const res = await api.model(slugValue)
    model.value = res.data
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载模型详情失败'
  } finally {
    loading.value = false
  }
}

watch(slug, () => void load(), { immediate: true })
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <RouterLink class="panel-more" to="/models" style="margin-left: 0">← 返回模型目录</RouterLink>
      </div>
    </div>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState v-else-if="!model" state="empty" title="模型不存在" message="请返回目录选择其他模型。" />
    <template v-else>
      <div class="detail-hero">
        <div style="display: grid; gap: var(--gap); min-width: 0">
          <section class="panel">
            <div class="panel-body" style="display: flex; gap: 14px; align-items: flex-start">
              <SourceAvatar :src="model.avatar_url" :name="model.display_name" :size="52" />
              <div style="min-width: 0; flex: 1">
                <h1 class="detail-title">{{ model.display_name }}</h1>
                <p class="page-sub">发布方：{{ model.provider }}</p>
                <div class="detail-meta">
                  <span v-if="model.open_weights !== null" class="chip" :class="model.open_weights ? 'success' : ''">
                    {{ model.open_weights ? '开放权重' : '闭源权重' }}
                  </span>
                  <span v-else class="chip">权重未标注</span>
                  <span v-if="model.license_name" class="chip">{{ model.license_name }}</span>
                  <span v-if="model.context_window" class="chip">{{ formatCompact(model.context_window) }} tokens 上下文</span>
                  <span v-if="model.release_date" class="chip">{{ formatDate(model.release_date) }} 发布</span>
                  <span class="chip accent">{{ categoryLabel(model.category) }}</span>
                </div>
                <div style="display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px">
                  <a
                    v-if="model.official_url"
                    class="btn btn-ghost btn-sm"
                    :href="model.official_url"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    官方页面 ↗
                  </a>
                </div>
              </div>
            </div>
          </section>

          <section class="panel">
            <div class="panel-head">
              <h2 class="panel-title">简介</h2>
            </div>
            <div class="panel-body">
              <div v-if="model.description_zh" class="prose">
                <p>{{ model.description_zh }}</p>
              </div>
              <p v-else class="state" style="padding: 20px">来源未提供中文简介。</p>
            </div>
          </section>

          <section class="panel">
            <div class="panel-head">
              <h2 class="panel-title">基准测试结果</h2>
              <span class="panel-more" style="cursor: default">{{ model.results.length }} 条记录</span>
            </div>

            <div
              v-if="hasMultipleVersions"
              class="panel-body"
              style="display: flex; gap: 10px; align-items: flex-start; border-bottom: 1px solid var(--border)"
            >
              <span class="chip warning">注意</span>
              <span style="font-size: 12.5px; color: var(--muted); line-height: 1.6">
                不同 agent 配置/版本不可直接横比，仅在同一 benchmark 与同一配置内排序。
              </span>
            </div>

            <DataState
              v-if="!model.results.length"
              state="empty"
              title="暂无基准测试结果"
              message="该模型尚未收录可追溯的 benchmark 运行记录。"
            />
            <div v-else class="table-wrap">
              <table class="table">
                <thead>
                  <tr>
                    <th>基准</th>
                    <th>发布方</th>
                    <th>Agent 配置 / 版本</th>
                    <th class="num">得分</th>
                    <th class="num">排名</th>
                    <th>评测日期</th>
                    <th>来源</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(result, index) in model.results" :key="`${result.benchmark_key}-${result.model_version}-${index}`">
                    <td>
                      <span style="display: block">{{ result.benchmark_name }}</span>
                      <a
                        v-if="result.methodology_url"
                        :href="result.methodology_url"
                        target="_blank"
                        rel="noopener noreferrer"
                        style="font-size: 11.5px; color: var(--cyan)"
                      >
                        评测方法 ↗
                      </a>
                    </td>
                    <td>{{ result.publisher }}</td>
                    <td>{{ result.model_version || '未标注' }}</td>
                    <td class="num">
                      {{ formatScore(result.score) }}
                      <span style="color: var(--muted); font-size: 11px">{{ result.score_unit }}</span>
                    </td>
                    <td class="num">{{ rankText(result.rank) }}</td>
                    <td>{{ formatDate(result.evaluated_at) }}</td>
                    <td>
                      <a
                        :href="result.source_url"
                        target="_blank"
                        rel="noopener noreferrer"
                        style="color: var(--cyan)"
                      >
                        原始记录 ↗
                      </a>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p class="chart-note">
              排名仅在同一 benchmark、同一 agent 配置内可比；不同来源的分数可能采用不同评测框架与版本。
            </p>
          </section>

          <p class="chart-note" style="padding: 0">
            模型元数据来自 Hugging Face 等公开来源，基准结果来自发布方可追溯记录。本平台不重新运行基准测试，仅展示原始来源。
          </p>
        </div>

        <aside class="panel" style="height: fit-content">
          <div class="panel-head">
            <h2 class="panel-title">模型指标</h2>
          </div>
          <div class="panel-body">
            <dl class="kv">
              <dt>下载量</dt>
              <dd style="font-family: var(--font-mono)">{{ formatNumber(model.downloads) }}</dd>
              <dt>点赞</dt>
              <dd style="font-family: var(--font-mono)">{{ formatNumber(model.likes) }}</dd>
              <dt>观察得分</dt>
              <dd style="font-family: var(--font-mono)">
                {{ model.observation_score === null ? '—' : model.observation_score.toFixed(1) }}
              </dd>
              <dt>发布方</dt>
              <dd>{{ model.provider }}</dd>
              <dt>类别</dt>
              <dd>{{ categoryLabel(model.category) }}</dd>
              <dt>权重</dt>
              <dd>{{ model.open_weights === null ? '未标注' : model.open_weights ? '开放权重' : '闭源权重' }}</dd>
              <dt>许可证</dt>
              <dd>{{ model.license_name || '未标注' }}</dd>
              <dt>上下文</dt>
              <dd>{{ model.context_window ? `${formatNumber(model.context_window)} tokens` : '未标注' }}</dd>
              <dt>发布日期</dt>
              <dd>{{ formatDate(model.release_date) }}</dd>
            </dl>
          </div>
        </aside>
      </div>
    </template>
  </div>
</template>
