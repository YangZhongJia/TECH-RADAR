<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { adminApi, ApiError } from '@/api/client'
import type { SourceData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatDate, relativeTime } from '@/utils/format'
import { t } from '@/utils/i18n'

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
  healthy: 'src.statusHealthy',
  degraded: 'src.statusDegraded',
  idle: 'src.statusIdle',
  disabled: 'src.statusDisabled',
}

const runStatusLabels: Record<string, string> = {
  succeeded: 'src.runSucceeded',
  partial: 'src.runPartial',
  failed: 'src.runFailedStatus',
  running: 'src.runRunning',
  queued: 'src.runQueued',
}

function statusLabel(status: string): string {
  const key = statusLabels[status]
  return key ? t(key) : status
}

function statusChip(status: string): string {
  if (status === 'healthy') return 'success'
  if (status === 'degraded') return 'warning'
  if (status === 'disabled') return 'danger'
  return ''
}

function runStatusLabel(status: string): string {
  const key = runStatusLabels[status]
  return key ? t(key) : status
}

async function load(silent = false) {
  if (!silent) loading.value = true
  error.value = null
  try {
    const res = await adminApi.sources()
    sources.value = res.data
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('src.loadFailed')
  } finally {
    if (!silent) loading.value = false
  }
}

async function toggle(source: SourceData) {
  if (toggleBusy.value || runBusy.value) return
  const next = !source.enabled
  if (!window.confirm(`${t('src.confirmTogglePre')}${next ? t('src.enable') : t('src.disable')}${t('src.confirmToggleMid')}${source.name}${t('src.confirmToggleEnd')}`)) return
  toggleBusy.value = source.id
  actionError.value = null
  try {
    const res = await adminApi.toggleSource(source.id, next)
    source.enabled = res.data.enabled
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : t('src.toggleFailed')
  } finally {
    toggleBusy.value = null
  }
}

async function run(source: SourceData) {
  if (runBusy.value || toggleBusy.value) return
  if (!window.confirm(`${t('src.confirmRunPre')}${source.name}${t('src.confirmRunMid')}`)) return
  runBusy.value = source.key
  actionError.value = null
  runResult.value = null
  try {
    const res = await adminApi.runSource(source.key)
    runResult.value = { name: source.name, data: res.data }
    await load(true)
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : t('src.runFailed')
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
        <h1 class="page-title">{{ t('src.title') }}</h1>
        <p class="page-sub">{{ t('src.subtitle') }}</p>
      </div>
    </header>

    <p v-if="actionError" class="action-error" role="alert">{{ actionError }}</p>

    <div class="panel">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('src.sourcesTitle') }}</h2>
        <span class="panel-more">{{ sources.length }} {{ t('src.sourcesUnit') }}</span>
      </div>

      <DataState v-if="loading" state="loading" />
      <DataState v-else-if="error" state="error" :message="error" />
      <DataState v-else-if="!sources.length" state="empty" :title="t('src.emptyTitle')" :message="t('src.emptyMessage')" />
      <div v-else class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>{{ t('src.colSource') }}</th>
              <th>{{ t('src.colStatus') }}</th>
              <th>{{ t('src.colEnabled') }}</th>
              <th>{{ t('src.colLastSuccess') }}</th>
              <th>{{ t('src.colLastError') }}</th>
              <th>{{ t('src.colLastRun') }}</th>
              <th>{{ t('src.colActions') }}</th>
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
                  {{ source.enabled ? t('src.enabled') : t('src.disabled') }}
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
                  <div class="sub">{{ t('src.read') }} {{ source.last_run.read_count }} / {{ t('src.created') }} {{ source.last_run.created_count }} / {{ t('src.updated') }} {{ source.last_run.updated_count }}</div>
                </template>
                <span v-else class="sub">—</span>
              </td>
              <td>
                <button
                  class="btn btn-ghost btn-sm"
                  type="button"
                  :disabled="runBusy !== null || toggleBusy !== null"
                  :title="t('src.runNowTitle')"
                  @click="run(source)"
                >
                  {{ runBusy === source.key ? t('src.running') : t('src.runNow') }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <section v-if="runResult" class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('src.runResultTitle') }}</h2>
        <span class="panel-more">{{ runResult.name }}</span>
      </div>
      <div class="panel-body">
        <pre class="run-result">{{ runResultText }}</pre>
      </div>
    </section>

    <p class="chart-note" style="padding-top: 14px">
      {{ t('src.footNote') }}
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
