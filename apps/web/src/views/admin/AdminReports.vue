<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { adminApi, ApiError } from '@/api/client'
import DataState from '@/components/DataState.vue'
import { formatDate, formatNumber } from '@/utils/format'

interface ReportRow {
  id: string
  report_date: string
  title: string
  status: string
  published_at: string | null
  items: number
}

const loading = ref(true)
const error = ref<string | null>(null)
const reports = ref<ReportRow[]>([])

const buildBusy = ref(false)
const publishBusy = ref<string | null>(null)
const actionError = ref<string | null>(null)
const actionNotice = ref<string | null>(null)

const statusLabels: Record<string, string> = {
  draft: '草稿',
  published: '已发布',
}

function statusLabel(status: string): string {
  return statusLabels[status] ?? status
}

function statusChip(status: string): string {
  if (status === 'published') return 'success'
  return 'warning'
}

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await adminApi.reports()
    reports.value = res.data
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载日报列表失败'
  } finally {
    loading.value = false
  }
}

async function buildReport() {
  if (buildBusy.value || publishBusy.value) return
  if (!window.confirm('生成今日日报草稿？生成后仍为草稿，不会自动公开。')) return
  buildBusy.value = true
  actionError.value = null
  actionNotice.value = null
  try {
    const res = await adminApi.buildReport()
    const date = typeof res.data.report_date === 'string' ? res.data.report_date : '今日'
    actionNotice.value = `${date} 草稿已生成，请确认内容后再发布。`
    await load()
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : '生成日报草稿失败'
  } finally {
    buildBusy.value = false
  }
}

async function publish(report: ReportRow) {
  if (publishBusy.value || buildBusy.value) return
  if (!window.confirm(`确认发布《${report.title}》？\n发布后前台将立即可见，并写入审核日志。`)) return
  publishBusy.value = report.id
  actionError.value = null
  actionNotice.value = null
  try {
    await adminApi.publishReport(report.id)
    actionNotice.value = `《${report.title}》已发布。`
    await load()
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : '发布日报失败'
  } finally {
    publishBusy.value = null
  }
}

onMounted(() => {
  load()
})
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">每日日报</h1>
        <p class="page-sub">生成今日情报草稿，核对后再发布到前台。草稿默认不公开。</p>
      </div>
      <button class="btn btn-primary btn-sm" type="button" :disabled="buildBusy || publishBusy !== null" @click="buildReport">
        {{ buildBusy ? '生成中…' : '生成今日草稿' }}
      </button>
    </header>

    <p v-if="actionError" class="action-error" role="alert">{{ actionError }}</p>
    <p v-if="actionNotice" class="action-notice">{{ actionNotice }}</p>

    <div class="panel">
      <div class="panel-head">
        <h2 class="panel-title">日报列表</h2>
        <span class="panel-more">最近 30 份</span>
      </div>

      <DataState v-if="loading" state="loading" />
      <DataState v-else-if="error" state="error" :message="error" />
      <DataState v-else-if="!reports.length" state="empty" title="暂无日报" message="点击「生成今日草稿」创建第一份日报。" />
      <div v-else class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>日期</th>
              <th>标题</th>
              <th>状态</th>
              <th class="num">条目</th>
              <th>发布时间</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="report in reports" :key="report.id">
              <td class="nowrap mono">{{ report.report_date }}</td>
              <td>{{ report.title }}</td>
              <td><span class="chip" :class="statusChip(report.status)">{{ statusLabel(report.status) }}</span></td>
              <td class="num">{{ formatNumber(report.items) }}</td>
              <td class="nowrap">{{ report.published_at ? formatDate(report.published_at, true) : '—' }}</td>
              <td>
                <button
                  v-if="report.status !== 'published'"
                  class="btn btn-ghost btn-sm"
                  type="button"
                  :disabled="publishBusy !== null || buildBusy"
                  @click="publish(report)"
                >
                  {{ publishBusy === report.id ? '发布中…' : '发布' }}
                </button>
                <span v-else class="muted">已公开</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <section class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">发布口径</h2>
      </div>
      <div class="panel-body">
        <p class="note">
          草稿默认不公开，发布会写入审核日志。生成草稿只组装当日已发布情报与统计，不会改变前台内容；只有发布后，日报才会在
          <RouterLink to="/daily" target="_blank" rel="noopener noreferrer">每日情报</RouterLink>
          页面展示。
        </p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.action-error {
  margin-bottom: 12px;
  color: var(--error);
  font-size: 12.5px;
}

.action-notice {
  margin-bottom: 12px;
  color: var(--success);
  font-size: 12.5px;
}

.nowrap {
  white-space: nowrap;
}

.mono {
  font-family: var(--font-mono);
  font-size: 12px;
}

.muted {
  color: var(--muted-dim);
  font-size: 12px;
}

.note {
  color: var(--muted);
  font-size: 13px;
  line-height: 1.75;
}

.note a {
  color: var(--cyan);
}
</style>
