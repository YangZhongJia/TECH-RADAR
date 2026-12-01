<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { adminApi, ApiError } from '@/api/client'
import type { AdminOverviewData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatDate, formatNumber, relativeTime } from '@/utils/format'
import { t } from '@/utils/i18n'

interface AuditEntry {
  id: string
  action: string
  target_type: string
  target_id: string
  reason: string | null
  actor: string
  created_at: string
}

interface MetricItem {
  label: string
  value: string
  note: string
  compact?: boolean
}

const loading = ref(true)
const error = ref<string | null>(null)
const data = ref<AdminOverviewData | null>(null)

const auditLoading = ref(true)
const auditError = ref<string | null>(null)
const audit = ref<AuditEntry[]>([])

const metrics = computed<MetricItem[]>(() => {
  const d = data.value
  if (!d) return []
  return [
    { label: t('ov.mPending'), value: formatNumber(d.pending_review), note: t('ov.nPending') },
    { label: t('ov.mPublished'), value: formatNumber(d.published_intelligence), note: t('ov.nPublished') },
    { label: t('ov.mProjects'), value: formatNumber(d.projects), note: t('ov.nProjects') },
    { label: t('ov.mAgents'), value: formatNumber(d.agents), note: t('ov.nAgents') },
    { label: t('ov.mModels'), value: formatNumber(d.models), note: t('ov.nModels') },
    { label: t('ov.mReports'), value: formatNumber(d.reports), note: t('ov.nReports') },
    { label: t('ov.mDegraded'), value: formatNumber(d.sources_degraded), note: t('ov.nDegraded') },
    {
      label: t('ov.mLastRun'),
      value: d.last_success_at ? formatDate(d.last_success_at, true) : '—',
      note: d.last_success_at ? relativeTime(d.last_success_at) : t('ov.nLastRun'),
      compact: true,
    },
  ]
})

// Message keys, not translated text: t() runs at render so the switcher
// applies without a reload, matching the other admin views.
const quickLinks = [
  { to: '/admin/review', labelKey: 'ov.qReview', descKey: 'ov.dReview' },
  { to: '/admin/sources', labelKey: 'ov.qSources', descKey: 'ov.dSources' },
  { to: '/admin/tasks', labelKey: 'ov.qTasks', descKey: 'ov.dTasks' },
  { to: '/admin/reports', labelKey: 'ov.qReports', descKey: 'ov.dReports' },
]

const actionLabels: Record<string, string> = {
  edit: 'ov.actEdit',
  approve: 'ov.actApprove',
  reject: 'ov.actReject',
  archive: 'ov.actArchive',
  toggle: 'ov.actToggle',
  run: 'ov.actRun',
  build: 'ov.actBuild',
  publish: 'ov.actPublish',
}

const targetLabels: Record<string, string> = {
  intelligence: 'ov.tgtIntelligence',
  source: 'ov.tgtSource',
  report: 'ov.tgtReport',
}

function actionLabel(action: string): string {
  const key = actionLabels[action]
  return key ? t(key) : action
}

function targetLabel(entry: AuditEntry): string {
  const key = targetLabels[entry.target_type]
  return `${key ? t(key) : entry.target_type} · ${entry.target_id.slice(0, 8)}`
}

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await adminApi.overview()
    data.value = res.data
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('ov.loadFail')
  } finally {
    loading.value = false
  }
}

async function loadAudit() {
  auditLoading.value = true
  auditError.value = null
  try {
    const res = await adminApi.audit()
    audit.value = res.data.slice(0, 10)
  } catch (err) {
    auditError.value = err instanceof ApiError ? err.message : t('ov.auditFail')
  } finally {
    auditLoading.value = false
  }
}

onMounted(() => {
  load()
  loadAudit()
})
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('ov.title') }}</h1>
        <p class="page-sub">{{ t('ov.sub') }}</p>
      </div>
      <RouterLink class="btn btn-primary btn-sm" to="/admin/review">{{ t('ov.goReview') }}</RouterLink>
    </header>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <template v-else-if="data">
      <section class="metric-strip admin-metrics" :aria-label="t('ov.metricsAria')">
        <article v-for="metric in metrics" :key="metric.label" class="metric">
          <div style="min-width: 0">
            <div class="metric-value" :style="metric.compact ? 'font-size: 14px' : undefined">{{ metric.value }}</div>
            <div class="metric-label">{{ metric.label }}</div>
            <div class="metric-window">{{ metric.note }}</div>
          </div>
        </article>
      </section>

      <section class="quick-grid" :aria-label="t('ov.quickAria')">
        <RouterLink v-for="link in quickLinks" :key="link.to" :to="link.to" class="quick-link">
          <strong>{{ t(link.labelKey) }}</strong>
          <span>{{ t(link.descKey) }}</span>
        </RouterLink>
      </section>

      <section class="panel" style="margin-top: var(--gap)">
        <div class="panel-head">
          <h2 class="panel-title">{{ t('ov.auditTitle') }}</h2>
          <span class="panel-more">{{ t('ov.auditMore') }}</span>
        </div>

        <div class="panel-body">
          <DataState v-if="auditLoading" state="loading" />
          <DataState v-else-if="auditError" state="error" :message="auditError" />
          <DataState v-else-if="!audit.length" state="empty" :title="t('ov.emptyAudit')" :message="t('ov.emptyAuditMsg')" />
          <div v-else class="table-wrap">
            <table class="table">
              <thead>
                <tr>
                  <th>{{ t('ov.thTime') }}</th>
                  <th>{{ t('ov.thAction') }}</th>
                  <th>{{ t('ov.thTarget') }}</th>
                  <th>{{ t('ov.thActor') }}</th>
                  <th>{{ t('ov.thReason') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="entry in audit" :key="entry.id">
                  <td class="nowrap">{{ formatDate(entry.created_at, true) }}</td>
                  <td><span class="chip accent">{{ actionLabel(entry.action) }}</span></td>
                  <td class="mono">{{ targetLabel(entry) }}</td>
                  <td>{{ entry.actor }}</td>
                  <td class="reason">{{ entry.reason ?? '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.admin-metrics {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.quick-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--gap);
  margin-top: var(--gap);
}

.quick-link {
  display: grid;
  gap: 4px;
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: linear-gradient(160deg, var(--surface-2), var(--surface));
  transition: border-color 0.16s ease;
}

.quick-link:hover {
  border-color: var(--border-strong);
}

.quick-link strong {
  font-size: 13.5px;
  font-weight: 600;
}

.quick-link span {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

.nowrap {
  white-space: nowrap;
}

.mono {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--muted);
  white-space: nowrap;
}

.reason {
  color: var(--muted);
  max-width: 320px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@media (max-width: 1100px) {
  .admin-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .quick-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .admin-metrics {
    grid-template-columns: minmax(0, 1fr);
  }

  .quick-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
