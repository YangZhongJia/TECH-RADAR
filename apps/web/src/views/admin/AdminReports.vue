<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { adminApi, ApiError } from '@/api/client'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import DataState from '@/components/DataState.vue'
import { formatDate, formatNumber } from '@/utils/format'
import { t } from '@/utils/i18n'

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

// Which action is waiting for confirmation. `window.confirm` is not used: popup
// blockers and extensions suppress it, the call returns false, and the action
// silently never happens -- which is exactly how "build report" looked broken.
const pending = ref<{ kind: 'build' } | { kind: 'publish'; row: ReportRow } | null>(null)

const statusLabels: Record<string, string> = {
  draft: 'reports.statusDraft',
  published: 'reports.statusPublished',
}

function statusLabel(status: string): string {
  const key = statusLabels[status]
  return key ? t(key) : status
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
    error.value = err instanceof ApiError ? err.message : t('reports.loadFailed')
  } finally {
    loading.value = false
  }
}

async function buildReport() {
  if (buildBusy.value || publishBusy.value) return
  pending.value = null
  buildBusy.value = true
  actionError.value = null
  actionNotice.value = null
  try {
    const res = await adminApi.buildReport()
    const date = typeof res.data.report_date === 'string' ? res.data.report_date : t('reports.today')
    actionNotice.value = `${t('reports.buildDonePre')}${date}${t('reports.buildDonePost')}`
    await load()
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : t('reports.buildFailed')
  } finally {
    buildBusy.value = false
  }
}

async function publish(report: ReportRow) {
  if (publishBusy.value || buildBusy.value) return
  pending.value = null
  publishBusy.value = report.id
  actionError.value = null
  actionNotice.value = null
  try {
    await adminApi.publishReport(report.id)
    actionNotice.value = `${t('reports.publishedPre')}${report.title}${t('reports.publishedPost')}`
    await load()
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : t('reports.publishFailed')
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
        <h1 class="page-title">{{ t('reports.title') }}</h1>
        <p class="page-sub">{{ t('reports.subtitle') }}</p>
      </div>
      <button class="btn btn-primary btn-sm" type="button" :disabled="buildBusy || publishBusy !== null" @click="buildReport">
        {{ buildBusy ? t('reports.building') : t('reports.build') }}
      </button>
    </header>

    <p v-if="actionError" class="action-error" role="alert">{{ actionError }}</p>
    <p v-if="actionNotice" class="action-notice">{{ actionNotice }}</p>

    <div class="panel">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('reports.list') }}</h2>
        <span class="panel-more">{{ t('reports.recent30') }}</span>
      </div>

      <DataState v-if="loading" state="loading" />
      <DataState v-else-if="error" state="error" :message="error" />
      <DataState v-else-if="!reports.length" state="empty" :title="t('reports.emptyTitle')" :message="t('reports.emptyMessage')" />
      <div v-else class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>{{ t('reports.colDate') }}</th>
              <th>{{ t('reports.colTitle') }}</th>
              <th>{{ t('reports.colStatus') }}</th>
              <th class="num">{{ t('reports.colItems') }}</th>
              <th>{{ t('reports.colPublishedAt') }}</th>
              <th>{{ t('reports.colActions') }}</th>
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
                  {{ publishBusy === report.id ? t('reports.publishing') : t('reports.publish') }}
                </button>
                <span v-else class="muted">{{ t('reports.publicNow') }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <section class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('reports.policyTitle') }}</h2>
      </div>
      <div class="panel-body">
        <p class="note">
          {{ t('reports.policyA') }}<RouterLink to="/daily" target="_blank" rel="noopener noreferrer">{{ t('nav.daily') }}</RouterLink>{{ t('reports.policyB') }}
        </p>
      </div>
    </section>

    <ConfirmDialog
      :open="pending !== null"
      :title="pending?.kind === 'publish' ? t('reports.confirmPublishTitle') : t('reports.confirmBuildTitle')"
      :body="
        pending?.kind === 'publish'
          ? `${t('reports.confirmPublishPre')}${pending.row.title}${t('reports.confirmPublishPost')}`
          : t('reports.confirmBuild')
      "
      :confirm-label="pending?.kind === 'publish' ? t('reports.publish') : t('reports.build')"
      :busy="buildBusy || publishBusy !== null"
      @cancel="pending = null"
      @confirm="pending?.kind === 'publish' ? publish(pending.row) : buildReport()"
    />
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
