<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { Topic } from '@/types/api'
import DataState from '@/components/DataState.vue'
import TopicGrid from '@/components/TopicGrid.vue'
import { formatNumber } from '@/utils/format'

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
    error.value = err instanceof ApiError ? err.message : '加载主题索引失败'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">主题索引</h1>
        <p class="page-sub">
          主题由关键词规则从 GitHub topics 与项目描述中推导，用于组织已发布项目；它不是质量排名，也不代表编辑推荐。
        </p>
      </div>
      <RouterLink class="btn btn-ghost btn-sm" to="/methodology#topics">查看主题口径</RouterLink>
    </header>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState
      v-else-if="!topics.length"
      state="empty"
      title="暂无主题"
      message="主题标签在项目采集与规则归一化后生成，采集任务完成后会自动出现。"
    />
    <template v-else>
      <section class="panel" style="margin-bottom: var(--gap)">
        <div class="panel-body" style="display: flex; flex-wrap: wrap; gap: 24px; align-items: baseline">
          <span class="metric-label">主题总数 <strong class="metric-value" style="font-size: 16px">{{ formatNumber(topics.length) }}</strong></span>
          <span class="metric-label">有已发布项目 <strong class="metric-value" style="font-size: 16px">{{ formatNumber(activeTopics) }}</strong></span>
          <span class="metric-label">
            覆盖项目计数合计 <strong class="metric-value" style="font-size: 16px">{{ formatNumber(coveredProjects) }}</strong>
          </span>
          <span class="metric-window" style="margin-left: auto">同一项目可归入多个主题，计数不可相加为项目总数</span>
        </div>
      </section>

      <TopicGrid :topics="topics" />

      <p class="chart-note" style="padding-top: 14px">
        计数为当前已发布项目数；数量为 0 的主题保留入口，等待后续采集补足。主题标签的判定规则见
        <RouterLink class="inline-link" to="/methodology#topics">算法与数据口径</RouterLink>。
      </p>
    </template>
  </div>
</template>
