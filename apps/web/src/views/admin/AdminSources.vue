<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { adminApi, ApiError } from '@/api/client'
import type { SourceData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatDate, relativeTime } from '@/utils/format'

interface RunResult {
  name: string
  data: Record<string, unknown>
}

const loading = ref(true)
const error = ref<string | null>(null)
const sources = ref<SourceData[]>([])

const toggleBusy = ref<string | null>(null)
const runBusy = ref<string | null>(null)
const actionError = ref<string | null>(null)
const runResult = ref<RunResult | null>(null)

const runResultText = computed(() => (runResult.value ? JSON.stringify(runResult.value.data, null, 2) : ''))

const statusLabels: Record<string, string> = {
  healthy: '健康',
  degraded: '异常',
  idle: '空闲',
  disabled: '停用',
}

const runStatusLabels: Record<string, string> = {
  succeeded: '成功',
  partial: '部分成功',
  failed: '失败',
  running: '运行中',
  queued: '排队中',
}

function statusLabel(status: string): string {
  return statusLabels[status] ?? status
}

function statusChip(status: string): string {
  if (status === 'healthy') return 'success'
  if (status === 'degraded') return 'warning'
  if (status === 'disabled') return 'danger'
  return ''
}

function runStatusLabel(status: string): string {
  return runStatusLabels[status] ?? status
}

async function load(silent = false) {
  if (!silent) loading.value = true
  error.value = null
  try {
    const res = await adminApi.sources()
    sources.value = res.data
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载数据源失败'
  } finally {
    if (!silent) loading.value = false
  }
}

async function toggle(source: SourceData) {
  if (toggleBusy.value || runBusy.value) return
  const next = !source.enabled
  if (!window.confirm(`确认${next ? '启用' : '停用'}数据源「${source.name}」？`)) return
  toggleBusy.value = source.id
  actionError.value = null
  try {
    const res = await adminApi.toggleSource(source.id, next)
    source.enabled = res.data.enabled
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : '切换数据源状态失败'
  } finally {
    toggleBusy.value = null
  }
}

async function run(source: SourceData) {
  if (runBusy.value || toggleBusy.value) return
  if (!window.confirm(`立即采集「${source.name}」？\n手动运行是同步任务，可能耗时约 30 秒，期间请勿关闭页面。`)) return
  runBusy.value = source.key
  actionError.value = null
  runResult.value = null
  try {
    const res = await adminApi.runSource(source.key)
    runResult.value = { name: source.name, data: res.data }
    await load(true)
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : '手动采集失败'
  } finally {
    runBusy.value = null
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
        <h1 class="page-title">数据源</h1>
        <p class="page-sub">查看采集健康度、最近错误，并手动触发单次采集。手动采集为同步任务，可能耗时约 30 秒。</p>
      </div>
    </header>

    <p v-if="actionError" class="action-error" role="alert">{{ actionError }}</p>

    <div class="panel">
      <div class="panel-head">
        <h2 class="panel-title">采集来源</h2>
        <span class="panel-more">{{ sources.length }} 个来源</span>
      </div>

      <DataState v-if="loading" state="loading" />
      <DataState v-else-if="error" state="error" :message="error" />
      <DataState v-else-if="!sources.length" state="empty" title="暂无数据源" message="请检查后端初始化或采集配置。" />
      <div v-else class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>来源</th>
              <th>状态</th>
              <th>启用</th>
              <th>最近成功</th>
              <th>最近错误</th>
              <th>上次运行</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="source in sources" :key="source.id">
              <td>
                <div class="source-name">{{ source.name }}</div>
                <div class="source-key">{{ source.key }}</div>
              </td>
              <td><span class="chip" :class="statusChip(source.status)">{{ statusLabel(source.status) }}</span></td>
              <td>
                <button
                  class="toggle"
                  :class="{ on: source.enabled }"
                  type="button"
                  role="switch"
                  :aria-checked="source.enabled"
                  :disabled="toggleBusy !== null || runBusy !== null"
                  @click="toggle(source)"
                >
                  <span class="toggle-track"><span class="toggle-thumb"></span></span>
                  {{ source.enabled ? '已启用' : '已停用' }}
                </button>
              </td>
              <td class="nowrap">
                <div>{{ source.last_success_at ? formatDate(source.last_success_at, true) : '—' }}</div>
                <div v-if="source.last_success_at" class="sub">{{ relativeTime(source.last_success_at) }}</div>
              </td>
              <td>
                <span v-if="source.last_error" class="truncate" :title="source.last_error">{{ source.last_error }}</span>
                <span v-else class="sub">—</span>
                <div v-if="source.last_error_at" class="sub">{{ formatDate(source.last_error_at, true) }}</div>
              </td>
              <td>
                <template v-if="source.last_run">
                  <div class="nowrap">{{ runStatusLabel(source.last_run.status) }} · {{ relativeTime(source.last_run.started_at) }}</div>
                  <div class="sub">读 {{ source.last_run.read_count }} / 新增 {{ source.last_run.created_count }} / 更新 {{ source.last_run.updated_count }}</div>
                </template>
                <span v-else class="sub">—</span>
              </td>
              <td>
                <button
                  class="btn btn-ghost btn-sm"
                  type="button"
                  :disabled="runBusy !== null || toggleBusy !== null"
                  title="立即同步采集此来源"
                  @click="run(source)"
                >
                  {{ runBusy === source.key ? '采集中…' : '立即采集' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <section v-if="runResult" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">最近一次手动采集结果</h2>
        <span class="panel-more">{{ runResult.name }}</span>
      </div>
      <div class="panel-body">
        <pre class="run-result">{{ runResultText }}</pre>
      </div>
    </section>

    <p class="chart-note" style="padding-top: 14px">
      手动采集会同步写入采集记录与审核日志；若来源接口较慢，按钮会保持「采集中」状态直到请求返回。
    </p>
  </div>
</template>

<style scoped>
.action-error {
  margin-bottom: 12px;
  color: var(--error);
  font-size: 12.5px;
}

.source-name {
  font-size: 13px;
  font-weight: 560;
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

.sub {
  margin-top: 2px;
  color: var(--muted-dim);
  font-size: 11px;
  white-space: nowrap;
}

.truncate {
  display: block;
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--muted);
  font-size: 12px;
}

.toggle {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--muted);
  font-size: 11.5px;
  white-space: nowrap;
}

.toggle-track {
  width: 28px;
  height: 16px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--bg-deep);
  display: inline-flex;
  align-items: center;
  padding: 1px;
  transition: background-color 0.16s ease, border-color 0.16s ease;
}

.toggle-thumb {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: var(--muted-dim);
  transition: transform 0.16s ease, background-color 0.16s ease;
}

.toggle.on .toggle-track {
  background: var(--accent-soft);
  border-color: var(--accent);
}

.toggle.on .toggle-thumb {
  transform: translateX(12px);
  background: var(--accent);
}

.toggle:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.run-result {
  margin: 0;
  max-height: 340px;
  overflow: auto;
  padding: 12px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--bg-deep);
  color: var(--muted);
  font-family: var(--font-mono);
  font-size: 11.5px;
  line-height: 1.6;
}
</style>
