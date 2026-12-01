<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { ModelDetailData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatCompact, formatDate, formatNumber } from '@/utils/format'
import SourceAvatar from '@/components/SourceAvatar.vue'
import { t } from '@/utils/i18n'

const route = useRoute()

const model = ref<ModelDetailData | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)

const slug = computed(() => (typeof route.params.slug === 'string' ? route.params.slug : ''))

const categoryLabels: Record<string, string> = {
  general: 'modelCat.general',
  text_generation: 'modelCat.textGeneration',
  text_embedding: 'modelCat.textEmbedding',
  image_generation: 'modelCat.imageGeneration',
  multimodal: 'modelCat.multimodal',
  code: 'modelCat.code',
  'text-generation': 'modelCat.textGeneration',
  'image-text-to-text': 'modelCat.imageTextToText',
  'text-to-image': 'modelCat.textToImage',
  'automatic-speech-recognition': 'modelCat.speechRecognition',
  'feature-extraction': 'modelCat.featureExtraction',
  'text-to-speech': 'modelCat.textToSpeech',
  'image-classification': 'modelCat.imageClassification',
  'question-answering': 'modelCat.questionAnswering',
}

function categoryLabel(key: string): string {
  return categoryLabels[key] ? t(categoryLabels[key]) : key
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
    error.value = t('modelDetail.missingSlug')
    return
  }
  try {
    const res = await api.model(slugValue)
    model.value = res.data
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('modelDetail.loadFailed')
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
        <RouterLink class="panel-more" to="/models" style="margin-left: 0">{{ t('modelDetail.back') }}</RouterLink>
      </div>
    </div>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState v-else-if="!model" state="empty" :title="t('modelDetail.notFoundTitle')" :message="t('modelDetail.notFoundMessage')" />
    <template v-else>
      <div class="detail-hero">
        <div style="display: grid; gap: var(--gap); min-width: 0">
          <section class="panel">
            <div class="panel-body" style="display: flex; gap: 14px; align-items: flex-start">
              <SourceAvatar :src="model.avatar_url" :name="model.display_name" :size="52" />
              <div style="min-width: 0; flex: 1">
                <h1 class="detail-title">{{ model.display_name }}</h1>
                <p class="page-sub">{{ t('modelDetail.providerLine') }} {{ model.provider }}</p>
                <div class="detail-meta">
                  <span v-if="model.open_weights !== null" class="chip" :class="model.open_weights ? 'success' : ''">
                    {{ model.open_weights ? t('models.openWeights') : t('models.closedWeights') }}
                  </span>
                  <span v-else class="chip">{{ t('models.weightsUnlabeled') }}</span>
                  <span v-if="model.license_name" class="chip">{{ model.license_name }}</span>
                  <span v-if="model.context_window" class="chip">{{ formatCompact(model.context_window) }} tokens {{ t('modelDetail.contextWindow') }}</span>
                  <span v-if="model.release_date" class="chip">{{ formatDate(model.release_date) }} {{ t('modelDetail.releasedOn') }}</span>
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
                    {{ t('modelDetail.officialPage') }}
                  </a>
                </div>
              </div>
            </div>
          </section>

          <section class="panel">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('agent.intro') }}</h2>
            </div>
            <div class="panel-body">
              <div v-if="model.description_zh" class="prose">
                <p>{{ model.description_zh }}</p>
              </div>
              <p v-else class="state" style="padding: 20px">{{ t('modelDetail.noDescription') }}</p>
            </div>
          </section>

          <section class="panel">
            <div class="panel-head">
              <h2 class="panel-title">{{ t('modelDetail.benchResults') }}</h2>
              <span class="panel-more" style="cursor: default">{{ model.results.length }} {{ t('modelDetail.recordsUnit') }}</span>
            </div>

            <div
              v-if="hasMultipleVersions"
              class="panel-body"
              style="display: flex; gap: 10px; align-items: flex-start; border-bottom: 1px solid var(--border)"
            >
              <span class="chip warning">{{ t('modelDetail.caution') }}</span>
              <span style="font-size: 12.5px; color: var(--muted); line-height: 1.6">
                {{ t('modelDetail.cautionBody') }}
              </span>
            </div>

            <DataState
              v-if="!model.results.length"
              state="empty"
              :title="t('modelDetail.emptyTitle')"
              :message="t('modelDetail.emptyMessage')"
            />
            <div v-else class="table-wrap">
              <table class="table">
                <thead>
                  <tr>
                    <th>{{ t('modelDetail.colBenchmark') }}</th>
                    <th>{{ t('models.colProvider') }}</th>
                    <th>{{ t('modelDetail.colAgentConfig') }}</th>
                    <th class="num">{{ t('modelDetail.colScore') }}</th>
                    <th class="num">{{ t('modelDetail.colRank') }}</th>
                    <th>{{ t('modelDetail.colEvalDate') }}</th>
                    <th>{{ t('models.colSource') }}</th>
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
                        {{ t('models.methodologyLink') }}
                      </a>
                    </td>
                    <td>{{ result.publisher }}</td>
                    <td>{{ result.model_version || t('common.unlabeled') }}</td>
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
                        {{ t('modelDetail.rawRecord') }}
                      </a>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p class="chart-note">
              {{ t('modelDetail.rankNote') }}
            </p>
          </section>

          <p class="chart-note" style="padding: 0">
            {{ t('modelDetail.footer') }}
          </p>
        </div>

        <aside class="panel" style="height: fit-content">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('modelDetail.metricsTitle') }}</h2>
          </div>
          <div class="panel-body">
            <dl class="kv">
              <dt>{{ t('modelDetail.downloads') }}</dt>
              <dd style="font-family: var(--font-mono)">{{ formatNumber(model.downloads) }}</dd>
              <dt>{{ t('modelDetail.likes') }}</dt>
              <dd style="font-family: var(--font-mono)">{{ formatNumber(model.likes) }}</dd>
              <dt>{{ t('modelDetail.observationScore') }}</dt>
              <dd style="font-family: var(--font-mono)">
                {{ model.observation_score === null ? '—' : model.observation_score.toFixed(1) }}
              </dd>
              <dt>{{ t('models.colProvider') }}</dt>
              <dd>{{ model.provider }}</dd>
              <dt>{{ t('agent.category') }}</dt>
              <dd>{{ categoryLabel(model.category) }}</dd>
              <dt>{{ t('rankings.weights') }}</dt>
              <dd>{{ model.open_weights === null ? t('common.unlabeled') : model.open_weights ? t('models.openWeights') : t('models.closedWeights') }}</dd>
              <dt>{{ t('modelDetail.license') }}</dt>
              <dd>{{ model.license_name || t('common.unlabeled') }}</dd>
              <dt>{{ t('modelDetail.context') }}</dt>
              <dd>{{ model.context_window ? `${formatNumber(model.context_window)} tokens` : t('common.unlabeled') }}</dd>
              <dt>{{ t('modelDetail.releaseDate') }}</dt>
              <dd>{{ formatDate(model.release_date) }}</dd>
            </dl>
          </div>
        </aside>
      </div>
    </template>
  </div>
</template>
