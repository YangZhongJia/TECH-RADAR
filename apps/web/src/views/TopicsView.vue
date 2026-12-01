<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRefreshOnVisible } from '@/composables/useRefreshOnVisible'
import { RouterLink } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { Topic } from '@/types/api'
import DataState from '@/components/DataState.vue'
import TopicGrid from '@/components/TopicGrid.vue'
import { formatNumber } from '@/utils/format'
import { t } from '@/utils/i18n'

const loading = ref(true)
const error = ref<string | null>(null)
const topics = ref<Topic[]>([])

const coveredProjects = computed(() => topics.value.reduce((sum, topic) => sum + topic.count, 0))
const activeTopics = computed(() => topics.value.filter((topic) => topic.count > 0).length)

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await api.topics()
    topics.value = res.data
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('topic.loadIndexFailed')
  } finally {
    loading.value = false
  }
}

onMounted(load)
useRefreshOnVisible(load)
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('topic.backToIndex') }}</h1>
        <p class="page-sub">
          {{ t('topic.note') }}
        </p>
      </div>
      <RouterLink class="btn btn-ghost btn-sm" to="/methodology#topics">{{ t('method.topicsTitle') }}</RouterLink>
    </header>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState
      v-else-if="!topics.length"
      state="empty"
      :title="t('searchPage.emptyTopicsTitle')"
      :message="t('searchPage.emptyTopicsMessage')"
    />
    <template v-else>
      <section class="panel" style="margin-bottom: var(--gap)">
        <div class="panel-body" style="display: flex; flex-wrap: wrap; gap: 24px; align-items: baseline">
          <span class="metric-label">{{ t('topics.totalTopics') }} <strong class="metric-value" style="font-size: 16px">{{ formatNumber(topics.length) }}</strong></span>
          <span class="metric-label">{{ t('topics.withProjects') }} <strong class="metric-value" style="font-size: 16px">{{ formatNumber(activeTopics) }}</strong></span>
          <span class="metric-label">
            {{ t('topics.coverageSum') }} <strong class="metric-value" style="font-size: 16px">{{ formatNumber(coveredProjects) }}</strong>
          </span>
          <span class="metric-window" style="margin-left: auto">{{ t('topics.countNote') }}</span>
        </div>
      </section>

      <TopicGrid :topics="topics" />

      <p class="chart-note" style="padding-top: 14px">
        {{ t('topics.footerPre') }}
        <RouterLink class="inline-link" to="/methodology#topics">{{ t('method.title') }}</RouterLink>{{ t('topics.footerPost') }}
      </p>
    </template>
  </div>
</template>
