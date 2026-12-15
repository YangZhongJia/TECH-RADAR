<script setup lang="ts">
/**
 * Subscriber admin.
 *
 * The API only ever serialises a masked address, and the CSV export applies the
 * same mask: there is deliberately no way to read a full address from this
 * screen, so a screenshot or an export cannot leak the list.
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { adminApi, ApiError } from '@/api/client'
import type { SubscriberRowData, SubscriberStatsData } from '@/types/api'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import DataState from '@/components/DataState.vue'
import { formatDate, formatNumber } from '@/utils/format'
import { t } from '@/utils/i18n'

const STATUSES = ['pending', 'confirmed', 'unsubscribed', 'bounced', 'deleted'] as const
const FREQUENCIES = ['weekly', 'daily', 'major'] as const

const rows = ref<SubscriberRowData[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 50
const loading = ref(true)
const error = ref<string | null>(null)

const stats = ref<SubscriberStatsData | null>(null)
const statsLoading = ref(true)
const filters = reactive({ status: '', source: '', frequency: '', days: 0, q: '' })

const actionError = ref<string | null>(null)
const notice = ref<string | null>(null)
const rowBusy = ref<string | null>(null)
const exportBusy = ref(false)
const pending = ref<{ kind: 'unsubscribe' | 'delete'; row: SubscriberRowData } | null>(null)
const confirmBusy = ref(false)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))

function baseParams() {
  return {
    status: filters.status || undefined,
    source: filters.source.trim() || undefined,
    frequency: filters.frequency || undefined,
    days: filters.days || undefined,
    q: filters.q.trim() || undefined,
  }
}

async function loadStats() {
  statsLoading.value = true
  try {
    const res = await adminApi.subscriberStats()
    stats.value = res.data
  } catch {
    stats.value = null
  } finally {
    statsLoading.value = false
  }
}

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await adminApi.subscribers({ ...baseParams(), page: page.value, page_size: pageSize })
    rows.value = res.data
    total.value = res.meta?.total ?? res.data.length
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('asub.loadFailed')
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  page.value = 1
  load()
}

function resetFilters() {
  Object.assign(filters, { status: '', source: '', frequency: '', days: 0, q: '' })
  applyFilters()
}

function changePage(next: number) {
  page.value = Math.min(Math.max(1, next), totalPages.value)
  load()
}

async function resend(row: SubscriberRowData) {
  if (rowBusy.value) return
  rowBusy.value = `${row.id}:resend`
  actionError.value = null
  notice.value = null
  try {
    await adminApi.resendSubscriberConfirmation(row.id)
    notice.value = t('asub.resendDone')
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : t('asub.actionFailed')
  } finally {
    rowBusy.value = null
  }
}

async function confirmPending() {
  const target = pending.value
  if (!target || confirmBusy.value) return
  confirmBusy.value = true
  actionError.value = null
  notice.value = null
  try {
    if (target.kind === 'unsubscribe') {
      await adminApi.unsubscribeSubscriber(target.row.id)
      notice.value = t('asub.unsubscribed')
    } else {
      await adminApi.deleteSubscriber(target.row.id)
      notice.value = t('asub.deleted')
    }
    pending.value = null
    await Promise.all([load(), loadStats()])
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : t('asub.actionFailed')
  } finally {
    confirmBusy.value = false
  }
}

async function exportCsv() {
  if (exportBusy.value) return
  exportBusy.value = true
  actionError.value = null
  notice.value = null
  try {
    const blob = await adminApi.exportSubscribers(baseParams())
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'subscribers.csv'
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
    notice.value = t('asub.exportDone')
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : t('asub.exportFailed')
  } finally {
    exportBusy.value = false
  }
}

function statusLabel(status: string): string {
  const key = `ach.status.${status}`
  const text = t(key)
  return text === key ? status : text
}

function statusChip(status: string): string {
  if (status === 'confirmed') return 'success'
  if (status === 'pending') return 'warning'
  if (status === 'bounced' || status === 'deleted') return 'danger'
  return ''
}

function frequencyLabel(frequency: string): string {
  const key = `subscribe.${frequency}`
  const text = t(key)
  return text === key ? frequency : text
}

function utmText(row: SubscriberRowData): string {
  const parts = [row.utm_source, row.utm_medium, row.utm_campaign].filter(Boolean)
  return parts.length ? parts.join(' · ') : '—'
}

onMounted(() => {
  load()
  loadStats()
})
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('asub.title') }}</h1>
        <p class="page-sub">{{ t('asub.subtitle') }}</p>
      </div>
      <button class="btn btn-primary btn-sm" type="button" :disabled="exportBusy" @click="exportCsv">
        {{ exportBusy ? t('asub.exporting') : t('asub.export') }}
      </button>
    </header>

    <p v-if="actionError" class="action-error" role="alert">{{ actionError }}</p>
    <p v-if="notice" class="action-notice" role="status">{{ notice }}</p>

    <div class="stat-grid">
      <div class="panel stat-card">
        <span class="stat-label">{{ t('asub.statTotal') }}</span>
        <strong class="stat-value">{{ statsLoading ? '…' : formatNumber(stats?.total ?? 0) }}</strong>
      </div>
      <div class="panel stat-card">
        <span class="stat-label">{{ t('asub.statConfirmed') }}</span>
        <strong class="stat-value">{{ statsLoading ? '…' : formatNumber(stats?.confirmed ?? 0) }}</strong>
      </div>
      <div class="panel stat-card">
        <span class="stat-label">{{ t('asub.statPending') }}</span>
        <strong class="stat-value">{{ statsLoading ? '…' : formatNumber(stats?.pending ?? 0) }}</strong>
      </div>
      <div class="panel stat-card">
        <span class="stat-label">{{ t('asub.statNew7') }}</span>
        <strong class="stat-value">{{ statsLoading ? '…' : formatNumber(stats?.new_7d ?? 0) }}</strong>
      </div>
      <div class="panel stat-card">
        <span class="stat-label">{{ t('asub.statRate') }}</span>
        <strong class="stat-value">{{ statsLoading ? '…' : `${stats?.confirm_rate ?? 0}%` }}</strong>
      </div>
      <div class="panel stat-card">
        <span class="stat-label">{{ t('asub.statUnsub') }}</span>
        <strong class="stat-value">{{ statsLoading ? '…' : formatNumber(stats?.unsubscribed ?? 0) }}</strong>
      </div>
    </div>

    <section class="panel">
      <div class="toolbar">
        <input
          v-model="filters.q"
          class="input"
          type="search"
          :placeholder="t('asub.search')"
          style="min-width: 200px"
          @keyup.enter="applyFilters"
        />
        <select v-model="filters.status" class="select" :aria-label="t('asub.filterStatus')" @change="applyFilters">
          <option value="">{{ t('ach.all') }}</option>
          <option v-for="status in STATUSES" :key="status" :value="status">{{ statusLabel(status) }}</option>
        </select>
        <select v-model="filters.frequency" class="select" :aria-label="t('asub.filterFrequency')" @change="applyFilters">
          <option value="">{{ t('asub.filterFrequency') }}</option>
          <option v-for="frequency in FREQUENCIES" :key="frequency" :value="frequency">
            {{ frequencyLabel(frequency) }}
          </option>
        </select>
        <input
          v-model="filters.source"
          class="input"
          type="text"
          :placeholder="t('asub.sourcePlaceholder')"
          @keyup.enter="applyFilters"
        />
        <select v-model.number="filters.days" class="select" :aria-label="t('asub.filterDays')" @change="applyFilters">
          <option :value="0">{{ t('asub.daysAll') }}</option>
          <option :value="7">{{ t('asub.days7') }}</option>
          <option :value="30">{{ t('asub.days30') }}</option>
          <option :value="90">{{ t('asub.days90') }}</option>
        </select>
        <button class="btn btn-ghost btn-sm" type="button" @click="applyFilters">{{ t('asub.apply') }}</button>
        <button class="btn btn-ghost btn-sm" type="button" @click="resetFilters">{{ t('asub.reset') }}</button>
        <span class="muted" style="margin-left: auto">{{ total }} {{ t('common.items') }}</span>
      </div>

      <DataState v-if="loading" state="loading" />
      <DataState v-else-if="error" state="error" :message="error" />
      <DataState
        v-else-if="!rows.length"
        state="empty"
        :title="t('asub.emptyTitle')"
        :message="t('asub.emptyMessage')"
      />
      <div v-else class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>{{ t('asub.colEmail') }}</th>
              <th>{{ t('asub.colStatus') }}</th>
              <th>{{ t('asub.colFrequency') }}</th>
              <th>{{ t('asub.colSource') }}</th>
              <th>{{ t('asub.colUtm') }}</th>
              <th>{{ t('asub.colCreated') }}</th>
              <th>{{ t('asub.colConfirmed') }}</th>
              <th>{{ t('asub.colLastSent') }}</th>
              <th>{{ t('ach.actions') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.id">
              <td class="mono">{{ row.email_masked }}</td>
              <td><span class="chip" :class="statusChip(row.status)">{{ statusLabel(row.status) }}</span></td>
              <td>{{ frequencyLabel(row.frequency) }}</td>
              <td>{{ row.source ?? '—' }}</td>
              <td class="utm-cell">{{ utmText(row) }}</td>
              <td class="nowrap">{{ formatDate(row.created_at, true) }}</td>
              <td class="nowrap">{{ row.confirmed_at ? formatDate(row.confirmed_at, true) : '—' }}</td>
              <td class="nowrap">{{ row.last_sent_at ? formatDate(row.last_sent_at, true) : '—' }}</td>
              <td>
                <div class="row-actions">
                  <button
                    v-if="row.status === 'pending'"
                    class="btn btn-ghost btn-sm"
                    type="button"
                    :disabled="rowBusy !== null"
                    @click="resend(row)"
                  >
                    {{ rowBusy === `${row.id}:resend` ? t('asub.resending') : t('asub.resend') }}
                  </button>
                  <button
                    v-if="row.status !== 'unsubscribed' && row.status !== 'deleted'"
                    class="btn btn-ghost btn-sm"
                    type="button"
                    :disabled="rowBusy !== null"
                    @click="pending = { kind: 'unsubscribe', row }"
                  >
                    {{ t('asub.unsubscribe') }}
                  </button>
                  <button
                    class="btn btn-sm btn-danger"
                    type="button"
                    :disabled="rowBusy !== null"
                    @click="pending = { kind: 'delete', row }"
                  >
                    {{ t('asub.delete') }}
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-if="totalPages > 1" class="pager">
        <button class="btn btn-ghost btn-sm" type="button" :disabled="page <= 1" @click="changePage(page - 1)">
          {{ t('common.prev') }}
        </button>
        <span class="muted">{{ page }} / {{ totalPages }}</span>
        <button class="btn btn-ghost btn-sm" type="button" :disabled="page >= totalPages" @click="changePage(page + 1)">
          {{ t('common.next') }}
        </button>
      </div>
    </section>

    <ConfirmDialog
      :open="pending !== null"
      :title="pending?.kind === 'delete' ? t('asub.confirmDeleteTitle') : t('asub.confirmUnsubTitle')"
      :body="
        `${pending?.kind === 'delete' ? t('asub.confirmDeleteBody') : t('asub.confirmUnsubBody')} ${pending?.row.email_masked ?? ''}`
      "
      :confirm-label="pending?.kind === 'delete' ? t('asub.delete') : t('asub.unsubscribe')"
      :busy="confirmBusy"
      :danger="pending?.kind === 'delete'"
      @cancel="pending = null"
      @confirm="confirmPending"
    />
  </div>
</template>

<style scoped>
.muted {
  color: var(--muted-dim);
  font-size: 12px;
}

.mono {
  font-family: var(--font-mono);
  font-size: 12px;
}

.nowrap {
  white-space: nowrap;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 10px;
  margin-bottom: var(--gap);
}

.stat-card {
  display: grid;
  gap: 6px;
  padding: 14px 16px;
}

.stat-label {
  color: var(--muted);
  font-size: 11.5px;
}

.stat-value {
  font-family: var(--font-mono);
  font-size: 22px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.table {
  min-width: 1240px;
}

.utm-cell {
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row-actions {
  display: flex;
  gap: 6px;
  justify-content: flex-end;
  white-space: nowrap;
}

.pager {
  display: flex;
  align-items: center;
  gap: 12px;
  justify-content: center;
  padding: 12px;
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

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-danger {
  color: var(--error);
  border: 1px solid var(--error);
  background: transparent;
}
</style>
