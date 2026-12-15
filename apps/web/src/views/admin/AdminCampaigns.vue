<script setup lang="ts">
/**
 * Email campaign admin.
 *
 * Preview is the server-rendered email inside `<iframe sandbox="">`: the body
 * is operator Markdown and must never be able to run script in the console.
 * Sending is confirmed with the recipient estimate; once the campaign leaves
 * draft/failed the form is read-only, and a failed send can be retried because
 * the delivery ledger skips rows already sent.
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { adminApi, ApiError } from '@/api/client'
import type {
  CampaignData,
  CampaignDeliveryData,
  CampaignStatus,
  SubscriberStatsData,
} from '@/types/api'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import DataState from '@/components/DataState.vue'
import { formatDate } from '@/utils/format'
import { t } from '@/utils/i18n'

const STATUSES: CampaignStatus[] = ['draft', 'queued', 'sending', 'sent', 'failed']
const EDITABLE = new Set<string>(['draft', 'failed'])
const INTERESTS = [
  { key: 'ai_testing_tools', labelKey: 'subscribe.interest.tools' },
  { key: 'ai_testing_practice', labelKey: 'subscribe.interest.practice' },
  { key: 'industry', labelKey: 'subscribe.interest.industry' },
  { key: 'jobs', labelKey: 'subscribe.interest.jobs' },
] as const

interface CampaignDraft {
  subject: string
  preheader: string
  body_md: string
  interests: string[]
  source: string
  status: CampaignStatus
}

const rows = ref<CampaignData[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const loading = ref(true)
const error = ref<string | null>(null)
const statusFilter = ref<string>('')

const editing = ref(false)
const editingId = ref<string | null>(null)
const draft = reactive<CampaignDraft>(blankDraft())
const failures = ref<CampaignDeliveryData[]>([])
const detailLoading = ref(false)

const saving = ref(false)
const previewBusy = ref(false)
const testBusy = ref(false)
const sendBusy = ref(false)
const formError = ref<string | null>(null)
const notice = ref<string | null>(null)

const previewUrl = ref<string | null>(null)
const testEmail = ref('')
const confirmSend = ref(false)
const stats = ref<SubscriberStatsData | null>(null)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const locked = computed(() => !!editingId.value && !EDITABLE.has(draft.status))
const busy = computed(() => saving.value || previewBusy.value || testBusy.value || sendBusy.value)
const recipients = computed(() => {
  const row = rows.value.find((item) => item.id === editingId.value)
  if (row && row.total_recipients > 0) return row.total_recipients
  return stats.value?.confirmed ?? 0
})

function blankDraft(): CampaignDraft {
  return { subject: '', preheader: '', body_md: '', interests: [], source: '', status: 'draft' }
}

function fillDraft(campaign: CampaignData) {
  Object.assign(draft, {
    subject: campaign.subject,
    preheader: campaign.preheader ?? '',
    body_md: campaign.body_md,
    interests: [...(campaign.segment?.interests ?? [])],
    source: campaign.segment?.source ?? '',
    status: campaign.status,
  })
}

function applyCampaign(campaign: CampaignData) {
  editingId.value = campaign.id
  fillDraft(campaign)
}

function openCreate() {
  editing.value = true
  editingId.value = null
  Object.assign(draft, blankDraft())
  failures.value = []
  previewUrl.value = null
  formError.value = null
  notice.value = null
  testEmail.value = ''
}

async function openEdit(row: CampaignData) {
  editing.value = true
  editingId.value = row.id
  fillDraft(row)
  failures.value = []
  previewUrl.value = null
  formError.value = null
  notice.value = null
  testEmail.value = ''
  detailLoading.value = true
  try {
    const res = await adminApi.campaign(row.id)
    fillDraft(res.data)
    failures.value = res.data.recent_failures
  } catch {
    // The list row is enough to edit; failures are supplementary.
  } finally {
    detailLoading.value = false
  }
}

function closeEditor() {
  if (busy.value) return
  editing.value = false
  editingId.value = null
  previewUrl.value = null
  failures.value = []
  formError.value = null
  confirmSend.value = false
}

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await adminApi.campaigns({
      status: statusFilter.value || undefined,
      page: page.value,
      page_size: pageSize,
    })
    rows.value = res.data
    total.value = res.meta?.total ?? res.data.length
    if (editingId.value) {
      const updated = res.data.find((row) => row.id === editingId.value)
      if (updated) fillDraft(updated)
    }
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('acamp.loadFailed')
  } finally {
    loading.value = false
  }
}

async function loadStats() {
  try {
    const res = await adminApi.subscriberStats()
    stats.value = res.data
  } catch {
    stats.value = null
  }
}

function applyFilters() {
  page.value = 1
  load()
}

function changePage(next: number) {
  page.value = Math.min(Math.max(1, next), totalPages.value)
  load()
}

function nullable(value: string): string | null {
  const text = value.trim()
  return text ? text : null
}

function segment() {
  return {
    status: ['confirmed'],
    interests: [...draft.interests],
    source: nullable(draft.source),
  }
}

async function persist(): Promise<string> {
  if (!draft.subject.trim() || !draft.body_md.trim()) {
    throw new ApiError(t('acamp.required'), 'CLIENT_VALIDATION', 0, null)
  }
  if (editingId.value) {
    if (locked.value) return editingId.value
    const res = await adminApi.patchCampaign(editingId.value, {
      subject: draft.subject.trim(),
      preheader: nullable(draft.preheader),
      body_md: draft.body_md,
      segment: segment(),
    })
    applyCampaign(res.data)
    await load()
    return res.data.id
  }
  const res = await adminApi.createCampaign({
    subject: draft.subject.trim(),
    preheader: nullable(draft.preheader),
    body_md: draft.body_md,
    segment: segment(),
  })
  applyCampaign(res.data)
  await load()
  return res.data.id
}

async function saveDraft() {
  if (busy.value) return
  saving.value = true
  formError.value = null
  notice.value = null
  try {
    await persist()
    notice.value = t('acamp.saved')
  } catch (err) {
    formError.value = err instanceof ApiError ? err.message : t('acamp.actionFailed')
  } finally {
    saving.value = false
  }
}

async function refreshPreview() {
  if (busy.value) return
  previewBusy.value = true
  formError.value = null
  try {
    const id = await persist()
    previewUrl.value = `${adminApi.campaignPreviewUrl(id)}?v=${Date.now()}`
  } catch (err) {
    formError.value = err instanceof ApiError ? err.message : t('acamp.actionFailed')
  } finally {
    previewBusy.value = false
  }
}

async function sendTest() {
  if (busy.value) return
  formError.value = null
  notice.value = null
  const email = testEmail.value.trim()
  if (!email) {
    formError.value = t('acamp.testEmail')
    return
  }
  testBusy.value = true
  try {
    const id = await persist()
    await adminApi.testCampaign(id, email)
    notice.value = t('acamp.testSent')
  } catch (err) {
    formError.value = err instanceof ApiError ? err.message : t('acamp.testFailed')
  } finally {
    testBusy.value = false
  }
}

function askSend() {
  if (!editingId.value || busy.value || locked.value) return
  formError.value = null
  confirmSend.value = true
}

async function sendNow() {
  if (busy.value || locked.value) return
  sendBusy.value = true
  formError.value = null
  notice.value = null
  try {
    const id = await persist()
    const res = await adminApi.sendCampaign(id)
    draft.status = res.data.status as CampaignStatus
    confirmSend.value = false
    notice.value = `${t('acamp.send')} · ${res.data.status} · ${res.data.total_recipients}`
    await Promise.all([load(), loadStats()])
  } catch (err) {
    confirmSend.value = false
    formError.value = err instanceof ApiError ? err.message : t('acamp.sendFailed')
  } finally {
    sendBusy.value = false
  }
}

function statusLabel(status: string): string {
  const key = `ach.status.${status}`
  const text = t(key)
  return text === key ? status : text
}

function statusChip(status: string): string {
  if (status === 'sent') return 'success'
  if (status === 'failed') return 'danger'
  if (status === 'queued' || status === 'sending') return 'warning'
  return ''
}

function interestLabel(key: string): string {
  const entry = INTERESTS.find((item) => item.key === key)
  if (!entry) return key
  const text = t(entry.labelKey)
  return text === entry.labelKey ? key : text
}

function segmentText(campaign: CampaignData): string {
  const parts = (campaign.segment?.interests ?? []).map(interestLabel)
  if (campaign.segment?.source) parts.push(campaign.segment.source)
  return parts.length ? parts.join(' · ') : t('ach.status.confirmed')
}

function creatorText(value: string | null): string {
  return value ? value.slice(0, 8) : '—'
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
        <h1 class="page-title">{{ t('acamp.title') }}</h1>
        <p class="page-sub">{{ t('acamp.subtitle') }}</p>
      </div>
      <button class="btn btn-primary btn-sm" type="button" @click="openCreate">{{ t('acamp.new') }}</button>
    </header>

    <p v-if="notice && !editing" class="action-notice" role="status">{{ notice }}</p>

    <section class="panel">
      <div class="toolbar">
        <select v-model="statusFilter" class="select" :aria-label="t('acamp.filterStatus')" @change="applyFilters">
          <option value="">{{ t('ach.all') }}</option>
          <option v-for="status in STATUSES" :key="status" :value="status">{{ statusLabel(status) }}</option>
        </select>
        <span class="muted" style="margin-left: auto">{{ total }} {{ t('common.items') }}</span>
      </div>

      <DataState v-if="loading" state="loading" />
      <DataState v-else-if="error" state="error" :message="error" />
      <DataState
        v-else-if="!rows.length"
        state="empty"
        :title="t('acamp.emptyTitle')"
        :message="t('acamp.emptyMessage')"
      />
      <div v-else class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>{{ t('acamp.colSubject') }}</th>
              <th>{{ t('acamp.colStatus') }}</th>
              <th>{{ t('acamp.colSegment') }}</th>
              <th class="num">{{ t('acamp.colRecipients') }}</th>
              <th class="num">{{ t('acamp.colResult') }}</th>
              <th>{{ t('acamp.colCreator') }}</th>
              <th>{{ t('acamp.colCreated') }}</th>
              <th>{{ t('acamp.colSentAt') }}</th>
              <th>{{ t('ach.actions') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.id">
              <td class="subject-cell">{{ row.subject }}</td>
              <td><span class="chip" :class="statusChip(row.status)">{{ statusLabel(row.status) }}</span></td>
              <td class="segment-cell">{{ segmentText(row) }}</td>
              <td class="num">{{ row.total_recipients }}</td>
              <td class="num">{{ row.sent_count }} / {{ row.failed_count }}</td>
              <td class="mono">{{ creatorText(row.created_by) }}</td>
              <td class="nowrap">{{ formatDate(row.created_at, true) }}</td>
              <td class="nowrap">{{ row.sent_at ? formatDate(row.sent_at, true) : '—' }}</td>
              <td>
                <div class="row-actions">
                  <button class="btn btn-ghost btn-sm" type="button" @click="openEdit(row)">{{ t('ach.edit') }}</button>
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

    <section v-if="editing" class="panel editor">
      <div class="panel-head">
        <h2 class="panel-title">{{ editingId ? t('acamp.editorTitle') : t('acamp.newTitle') }}</h2>
        <span class="chip" :class="statusChip(draft.status)">{{ statusLabel(draft.status) }}</span>
        <button class="btn btn-ghost btn-sm panel-more" type="button" :disabled="busy" @click="closeEditor">
          {{ t('common.cancel') }}
        </button>
      </div>
      <div class="panel-body">
        <p v-if="locked" class="locked-note" role="status">{{ t('acamp.locked') }}</p>
        <p v-else-if="draft.status === 'failed'" class="locked-note">{{ t('acamp.retryHint') }}</p>
        <p v-if="formError" class="form-error" role="alert">{{ formError }}</p>
        <p v-if="notice" class="action-notice" role="status">{{ notice }}</p>

        <div class="editor-split">
          <div class="editor-form">
            <div class="field">
              <label for="campaign-subject">{{ t('acamp.subject') }}</label>
              <input id="campaign-subject" v-model="draft.subject" class="input" type="text" :disabled="locked || busy" />
            </div>
            <div class="field">
              <label for="campaign-preheader">{{ t('acamp.preheader') }}</label>
              <input id="campaign-preheader" v-model="draft.preheader" class="input" type="text" :disabled="locked || busy" />
            </div>
            <div class="field">
              <label for="campaign-body">{{ t('acamp.body') }}</label>
              <textarea
                id="campaign-body"
                v-model="draft.body_md"
                class="input body-input"
                rows="16"
                :disabled="locked || busy"
              ></textarea>
            </div>

            <fieldset class="field segment" :disabled="locked || busy">
              <legend>{{ t('acamp.segment') }}</legend>
              <p class="hint">{{ t('acamp.segmentStatus') }}</p>
              <div class="checks">
                <label v-for="interest in INTERESTS" :key="interest.key" class="check">
                  <input v-model="draft.interests" type="checkbox" :value="interest.key" :disabled="locked || busy" />
                  <span>{{ interestLabel(interest.key) }}</span>
                </label>
              </div>
              <label class="field-label" for="campaign-source">{{ t('acamp.segmentSource') }}</label>
              <input
                id="campaign-source"
                v-model="draft.source"
                class="input"
                type="text"
                :placeholder="t('acamp.sourcePlaceholder')"
                :disabled="locked || busy"
              />
            </fieldset>

            <div class="field">
              <label for="campaign-test-email">{{ t('acamp.testEmail') }}</label>
              <div class="inline-action">
                <input
                  id="campaign-test-email"
                  v-model="testEmail"
                  class="input"
                  type="email"
                  :disabled="locked || busy"
                />
                <button class="btn btn-ghost btn-sm" type="button" :disabled="locked || busy" @click="sendTest">
                  {{ testBusy ? t('acamp.sendingTest') : t('acamp.testSend') }}
                </button>
              </div>
            </div>

            <div class="action-bar">
              <button class="btn btn-primary btn-sm" type="button" :disabled="locked || busy" @click="saveDraft">
                {{ saving ? t('ach.saving') : t('acamp.saveDraft') }}
              </button>
              <button class="btn btn-ghost btn-sm" type="button" :disabled="busy" @click="refreshPreview">
                {{ previewBusy ? t('common.working') : t('acamp.preview') }}
              </button>
              <button
                class="btn btn-sm btn-success"
                type="button"
                :disabled="!editingId || busy || locked"
                @click="askSend"
              >
                {{ sendBusy ? t('acamp.sending') : t('acamp.send') }}
              </button>
            </div>
          </div>

          <aside class="editor-preview">
            <h3>{{ t('ach.preview') }}</h3>
            <p class="hint">{{ t('acamp.previewHint') }}</p>
            <DataState v-if="detailLoading" state="loading" />
            <div v-else class="frame-wrap">
              <iframe
                v-if="previewUrl"
                :src="previewUrl"
                sandbox=""
                :title="t('acamp.previewIframeTitle')"
                loading="lazy"
              ></iframe>
              <p v-else class="muted preview-empty">{{ t('acamp.previewUnavailable') }}</p>
            </div>

            <div v-if="editingId" class="failures">
              <h4>{{ t('acamp.failures') }}</h4>
              <p v-if="!failures.length" class="muted">{{ t('acamp.noFailures') }}</p>
              <ul v-else>
                <li v-for="failure in failures" :key="failure.id">
                  <span class="mono">{{ failure.subscriber_id.slice(0, 8) }}</span>
                  <span class="muted">{{ failure.error ?? failure.status }}</span>
                </li>
              </ul>
            </div>
          </aside>
        </div>
      </div>
    </section>

    <ConfirmDialog
      :open="confirmSend"
      :title="t('acamp.sendConfirmTitle')"
      :body="`${t('acamp.sendConfirmPre')}${recipients}${t('acamp.sendConfirmPost')}${draft.subject}`"
      :confirm-label="t('acamp.send')"
      :busy="sendBusy"
      danger
      @cancel="confirmSend = false"
      @confirm="sendNow"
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

.table {
  min-width: 1180px;
}

.subject-cell {
  max-width: 300px;
  color: var(--fg);
  font-weight: 560;
}

.segment-cell {
  max-width: 220px;
}

.row-actions {
  display: flex;
  justify-content: flex-end;
}

.pager {
  display: flex;
  align-items: center;
  gap: 12px;
  justify-content: center;
  padding: 12px;
}

.editor {
  margin-top: var(--gap);
}

.editor-split {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr);
  gap: var(--gap);
  align-items: start;
}

.editor-form {
  min-width: 0;
}

.editor-preview {
  min-width: 0;
  border-left: 1px solid var(--border);
  padding-left: var(--gap);
}

.editor-preview h3 {
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 6px;
}

.field {
  display: grid;
  gap: 6px;
  margin-bottom: 12px;
}

.field label,
.field-label {
  color: var(--muted);
  font-size: 11.5px;
}

.field .input,
.field .select {
  width: 100%;
}

.field-label {
  display: block;
  margin: 8px 0 4px;
}

textarea.input {
  resize: vertical;
  line-height: 1.6;
}

.body-input {
  font-family: var(--font-mono);
  font-size: 12px;
}

.segment {
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 10px 12px;
  margin: 0 0 12px;
}

.segment legend {
  padding: 0 6px;
  color: var(--muted);
  font-size: 11.5px;
}

.checks {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.check {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--fg);
  font-size: 12.5px;
}

.hint {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.6;
  margin-bottom: 8px;
}

.frame-wrap {
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
  background: #fff;
  min-height: 320px;
}

.frame-wrap iframe {
  display: block;
  width: 100%;
  height: 460px;
  border: 0;
  background: #fff;
}

.preview-empty {
  padding: 24px 14px;
  text-align: center;
}

.failures {
  margin-top: 14px;
}

.failures h4 {
  font-size: 12px;
  font-weight: 600;
  margin-bottom: 6px;
}

.failures ul {
  display: grid;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: 11.5px;
}

.failures li {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  border-top: 1px solid var(--border);
  padding-top: 5px;
}

.inline-action {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}

.inline-action .input {
  flex: 1;
  min-width: 180px;
}

.locked-note {
  color: var(--warning);
  font-size: 12.5px;
  margin-bottom: 10px;
}

.form-error {
  color: var(--error);
  font-size: 12.5px;
  line-height: 1.6;
  margin-bottom: 8px;
  white-space: pre-wrap;
}


.action-notice {
  margin: 8px 0;
  color: var(--success);
  font-size: 12.5px;
}

.action-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-success {
  background: var(--success);
  color: #04120b;
}

.btn-danger {
  color: var(--error);
  border: 1px solid var(--error);
  background: transparent;
}

@media (max-width: 1180px) {
  .editor-split {
    grid-template-columns: minmax(0, 1fr);
  }

  .editor-preview {
    border-left: 0;
    border-top: 1px solid var(--border);
    padding-left: 0;
    padding-top: var(--gap);
  }
}
</style>
