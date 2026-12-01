<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { adminApi, ApiError } from '@/api/client'
import type { TaskData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatDate, formatNumber } from '@/utils/format'

const pageSize = 20

const loading = ref(true)
const error = ref<string | null>(null)
const tasks = ref<TaskData[]>([])
const total = ref(0)
const page = ref(1)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))

const statusLabels: Record<string, string> = {
  succeeded: '成功',
  partial: '部分成功',
  failed: '失败',
  running: '运行中',
  queued: '排队中',
}

const triggerLabels: Record<string, string> = {
  manual: '手动',
  schedule: '定时',
  retry: '重试',
  bootstrap: '初始化',
}

function statusLabel(status: string): string {
  return statusLabels[status] ?? status
}

function statusChip(status: string): string {
  if (status === 'succeeded') return 'success'
  if (status === 'partial') return 'warning'
  if (status === 'failed') return 'danger'
  if (status === 'running') return 'accent'
  return ''
}

function triggerLabel(trigger: string): string {
  return triggerLabels[trigger] ?? trigger
}

function duration(task: TaskData): string {
  if (!task.finished_at) return task.status === 'running' ? '运行中' : '—'
  const start = Date.parse(task.started_at)
  const finish = Date.parse(task.finished_at)
  if (Number.isNaN(start) || Number.isNaN(finish) || finish < start) return '—'
  const seconds = (finish - start) / 1000
  if (seconds < 10) return `${seconds.toFixed(1)}s`
  if (seconds < 60) return `${Math.round(seconds)}s`
  return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`
}

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await adminApi.tasks({ page: page.value, page_size: pageSize })
    tasks.value = res.data
    total.value = res.meta.total ?? res.data.length
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载采集任务失败'
  } finally {
    loading.value = false
  }
}

function changePage(next: number) {
  page.value = Math.min(Math.max(1, next), totalPages.value)
  load()
}

onMounted(() => {
  load()
})
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">采集任务</h1>
        <p class="page-sub">按开始时间倒序展示采集运行记录，包含请求量与写入计数。</p>
      </div>
      <span class="chip">共 {{ formatNumber(total) }} 条</span>
    </header>

    <div class="panel">
      <div class="panel-head">
        <h2 class="panel-title">运行记录</h2>
        <span class="panel-more">第 {{ page }} / {{ totalPages }} 页</span>
      </div>

      <DataState v-if="loading" state="loading" />
      <DataState v-else-if="error" state="error" :message="error" />
      <DataState v-else-if="!tasks.length" state="empty" title="暂无采集任务" message="数据源运行后会在这里留下记录。" />
      <div v-else class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>来源</th>
              <th>状态</th>
              <th>触发</th>
              <th>开始时间</th>
              <th>耗时</th>
              <th class="num">请求</th>
              <th class="num">读取</th>
              <th class="num">新增</th>
              <th class="num">更新</th>
              <th class="num">跳过</th>
              <th class="num">失败</th>
              <th>错误</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="task in tasks" :key="task.id">
              <td>
                <div class="source-name">{{ task.source_name }}</div>
                <div class="source-key">{{ task.source_key }}</div>
              </td>
              <td><span class="chip" :class="statusChip(task.status)">{{ statusLabel(task.status) }}</span></td>
              <td>{{ triggerLabel(task.trigger) }}</td>
              <td class="nowrap">{{ formatDate(task.started_at, true) }}</td>
              <td class="nowrap mono">{{ duration(task) }}</td>
              <td class="num">{{ formatNumber(task.requests) }}</td>
              <td class="num">{{ formatNumber(task.read_count) }}</td>
              <td class="num">{{ formatNumber(task.created_count) }}</td>
              <td class="num">{{ formatNumber(task.updated_count) }}</td>
              <td class="num">{{ formatNumber(task.skipped_count) }}</td>
              <td class="num">{{ formatNumber(task.failed_count) }}</td>
              <td>
                <span v-if="task.error_summary" class="truncate" :title="task.error_summary">{{ task.error_summary }}</span>
                <span v-else class="muted">—</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-if="!loading && !error && total > pageSize" class="toolbar" style="border-bottom: 0; border-top: 1px solid var(--border)">
        <button class="btn btn-ghost btn-sm" type="button" :disabled="page <= 1 || loading" @click="changePage(page - 1)">上一页</button>
        <span style="color: var(--muted); font-size: 12px">第 {{ page }} / {{ totalPages }} 页</span>
        <button class="btn btn-ghost btn-sm" type="button" :disabled="page >= totalPages || loading" @click="changePage(page + 1)">下一页</button>
      </div>
    </div>

    <p class="chart-note" style="padding-top: 14px">
      读取出错不会阻断其他数据源；任务失败原因会截断展示，悬停可查看完整内容。
    </p>
  </div>
</template>

<style scoped>
.btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.source-name {
  font-size: 13px;
  font-weight: 560;
  white-space: nowrap;
}

.source-key {
  margin-top: 2px;
  color: var(--muted-dim);
  font-family: var(--font-mono);
  font-size: 10.5px;
}

.nowrap {
  white-space: nowrap;
}

.mono {
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
}

.muted {
  color: var(--muted-dim);
}

.truncate {
  display: block;
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--muted);
  font-size: 12px;
}
</style>
