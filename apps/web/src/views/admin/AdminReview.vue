<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { adminApi, api, ApiError } from '@/api/client'
import type { Category, ReviewDetailData, ReviewQueueItem } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { categoryName, formatDate, formatNumber, relativeTime } from '@/utils/format'
import { t } from '@/utils/i18n'

type ActionKind = 'save' | 'approve' | 'reject' | 'archive'

const statusTabs = [
  { value: '', labelKey: 'review.statusPending' },
  { value: 'published', labelKey: 'review.statusPublished' },
  { value: 'rejected', labelKey: 'review.statusRejected' },
  { value: 'archived', labelKey: 'review.statusArchived' },
] as const

type StatusFilter = (typeof statusTabs)[number]['value']

const pageSize = 20

const queue = ref<ReviewQueueItem[]>([])
const total = ref(0)
const page = ref(1)
const queueLoading = ref(true)
const queueError = ref<string | null>(null)

const statusFilter = ref<StatusFilter>('')
const categoryFilter = ref('')

const categories = ref<Category[]>([])
const selectedId = ref<string | null>(null)

const detail = ref<ReviewDetailData | null>(null)
const detailLoading = ref(false)
const detailError = ref<string | null>(null)

const title = ref('')
const summary = ref('')
const whyItMatters = ref('')
const bodyMd = ref('')
const tagsText = ref('')

const rejectReason = ref('')
const acting = ref<ActionKind | null>(null)
const actionError = ref<string | null>(null)
const actionNotice = ref<string | null>(null)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))

const statusLabels: Record<string, string> = {
  in_review: 'review.statusPending',
  draft: 'review.statusPending',
  enriched: 'review.statusPending',
  discovered: 'review.statusPending',
  published: 'review.statusPublished',
  rejected: 'review.statusRejected',
  archived: 'review.statusArchived',
}

const itemTypeLabels: Record<string, string> = {
  project: 'review.typeProject',
  discussion: 'review.typeDiscussion',
  paper: 'review.typePaper',
  article: 'review.typeArticle',
  news: 'review.typeNews',
  release: 'review.typeRelease',
}

const actionLabels: Record<string, string> = {
  edit: 'review.actionEdit',
  approve: 'review.actionApprove',
  reject: 'review.actionReject',
  archive: 'review.actionArchive',
}

const snapshot = computed(() => detail.value?.entity_snapshot ?? {})
const hasSnapshot = computed(() => Object.keys(snapshot.value).length > 0)
const repositoryUrl = computed(() => {
  const value = snapshot.value.repository_url
  return typeof value === 'string' && value ? value : null
})

function statusLabel(status: string): string {
  const key = statusLabels[status]
  return key ? t(key) : status
}

function statusChip(status: string): string {
  if (status === 'published') return 'success'
  if (status === 'rejected') return 'danger'
  if (status === 'archived') return ''
  return 'warning'
}

function itemTypeLabel(type: string): string {
  const key = itemTypeLabels[type]
  return key ? t(key) : type
}

function actionLabel(action: string): string {
  const key = actionLabels[action]
  return key ? t(key) : action
}

function snapshotString(key: string): string {
  const value = snapshot.value[key]
  return typeof value === 'string' && value ? value : '—'
}

function snapshotNumber(key: string): string {
  const value = snapshot.value[key]
  return typeof value === 'number' ? formatNumber(value) : '—'
}

function confidenceText(value: number | null): string {
  if (value === null) return '—'
  return `${Math.round(value * 100)}%`
}

function fillForm(item: ReviewDetailData) {
  title.value = item.title
  summary.value = item.summary
  whyItMatters.value = item.why_it_matters ?? ''
  bodyMd.value = item.body_md ?? ''
  tagsText.value = item.tags.join(', ')
}

function clearForm() {
  title.value = ''
  summary.value = ''
  whyItMatters.value = ''
  bodyMd.value = ''
  tagsText.value = ''
}

async function selectItem(id: string, resetFeedback = true) {
  selectedId.value = id
  detailLoading.value = true
  detailError.value = null
  if (resetFeedback) {
    actionError.value = null
    actionNotice.value = null
    rejectReason.value = ''
  }
  try {
    const res = await adminApi.review(id)
    detail.value = res.data
    fillForm(res.data)
  } catch (err) {
    detail.value = null
    detailError.value = err instanceof ApiError ? err.message : t('review.loadDetailFailed')
  } finally {
    detailLoading.value = false
  }
}

function onQueueClick(id: string) {
  if (acting.value) return
  if (selectedId.value === id && detail.value) return
  selectItem(id)
}

async function loadQueue(preferredId: string | null) {
  queueLoading.value = true
  queueError.value = null
  try {
    const res = await adminApi.queue({
      status: statusFilter.value || undefined,
      category: categoryFilter.value || undefined,
      page: page.value,
      page_size: pageSize,
    })
    queue.value = res.data
    total.value = res.meta.total ?? res.data.length
    const next = res.data.find((item) => item.id === preferredId) ?? res.data[0] ?? null
    if (next) {
      if (next.id !== selectedId.value || !detail.value) {
        await selectItem(next.id)
      }
    } else {
      selectedId.value = null
      detail.value = null
      detailError.value = null
      clearForm()
    }
  } catch (err) {
    queueError.value = err instanceof ApiError ? err.message : t('review.loadQueueFailed')
  } finally {
    queueLoading.value = false
  }
}

function applyFilters() {
  page.value = 1
  selectedId.value = null
  detail.value = null
  clearForm()
  loadQueue(null)
}

function changePage(next: number) {
  page.value = Math.min(Math.max(1, next), totalPages.value)
  loadQueue(null)
}

async function afterMutation(id: string) {
  const notice = actionNotice.value
  await loadQueue(id)
  if (queue.value.some((item) => item.id === id)) {
    await selectItem(id, false)
  }
  if (notice) actionNotice.value = notice
}

async function runAction(kind: ActionKind) {
  if (!detail.value || acting.value) return
  actionError.value = null
  actionNotice.value = null

  const item = detail.value
  if (kind === 'save') {
    if (!title.value.trim()) {
      actionError.value = t('review.titleRequired')
      return
    }
    if (!window.confirm(`${t('review.confirmSavePre')}${item.title}${t('review.confirmSavePost')}`)) return
  }
  if (kind === 'approve') {
    if (!window.confirm(`${t('review.confirmApprovePre')}${item.title}${t('review.confirmApprovePost')}`)) return
  }
  if (kind === 'reject') {
    const reason = rejectReason.value.trim()
    if (!reason) {
      actionError.value = t('review.rejectReasonRequired')
      return
    }
    if (!window.confirm(`${t('review.confirmRejectPre')}${item.title}${t('review.confirmRejectPost')}${reason}`)) return
  }
  if (kind === 'archive') {
    if (!window.confirm(`${t('review.confirmArchivePre')}${item.title}${t('review.confirmArchivePost')}`)) return
  }

  acting.value = kind
  try {
    let res: Awaited<ReturnType<typeof adminApi.review>>
    if (kind === 'save') {
      res = await adminApi.patchReview(item.id, {
        title: title.value.trim(),
        summary: summary.value.trim(),
        why_it_matters: whyItMatters.value.trim() || null,
        body_md: bodyMd.value.trim() || null,
        tags: tagsText.value
          .split(',')
          .map((tag) => tag.trim())
          .filter(Boolean),
      })
      actionNotice.value = t('review.saved')
    } else if (kind === 'approve') {
      res = await adminApi.approve(item.id)
      actionNotice.value = t('review.approved')
    } else if (kind === 'reject') {
      res = await adminApi.reject(item.id, rejectReason.value.trim())
      actionNotice.value = t('review.rejected')
    } else {
      res = await adminApi.archive(item.id)
      actionNotice.value = t('review.archived')
    }
    detail.value = res.data
    fillForm(res.data)
    rejectReason.value = ''
    await afterMutation(item.id)
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : t('review.actionFailed')
  } finally {
    acting.value = null
  }
}

onMounted(async () => {
  loadQueue(null)
  try {
    const res = await api.categories()
    categories.value = res.data
  } catch {
    categories.value = []
  }
})
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('review.title') }}</h1>
        <p class="page-sub">{{ t('review.subtitle') }}</p>
      </div>
      <span class="chip">{{ t('review.totalPrefix') }} {{ formatNumber(total) }} {{ t('common.items') }}</span>
    </header>

    <div class="grid grid-12">
      <div class="col-4">
        <div class="panel">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('review.queue') }}</h2>
            <span class="panel-more">{{ t('common.page') }} {{ page }} / {{ totalPages }}{{ t('common.pageSuffix') }}</span>
          </div>

          <div class="panel-body" style="padding-bottom: 10px">
            <div class="tabs" role="tablist" :aria-label="t('review.statusLabel')">
              <button
                v-for="tab in statusTabs"
                :key="tab.value"
                class="tab"
                :class="{ active: statusFilter === tab.value }"
                type="button"
                role="tab"
                :aria-selected="statusFilter === tab.value"
                @click="statusFilter = tab.value; applyFilters()"
              >
                {{ t(tab.labelKey) }}
              </button>
            </div>
            <select
              class="select"
              :value="categoryFilter"
              :aria-label="t('projects.categoryFilter')"
              style="width: 100%; margin-top: 10px"
              @change="categoryFilter = ($event.target as HTMLSelectElement).value; applyFilters()"
            >
              <option value="">{{ t('common.allCategories') }}</option>
              <option v-for="category in categories" :key="category.key" :value="category.key">
                {{ category.name_zh }}
              </option>
            </select>
          </div>

          <div v-if="queueLoading" class="queue-state">
            <DataState state="loading" />
          </div>
          <DataState v-else-if="queueError" state="error" :message="queueError" />
          <DataState
            v-else-if="!queue.length"
            state="empty"
            :title="t('review.emptyTitle')"
            :message="t('review.emptyMessage')"
          />
          <div v-else class="queue-list">
            <button
              v-for="item in queue"
              :key="item.id"
              class="queue-item"
              :class="{ active: item.id === selectedId }"
              type="button"
              :disabled="acting !== null"
              @click="onQueueClick(item.id)"
            >
              <span class="queue-title">{{ item.title }}</span>
              <span class="queue-summary">{{ item.summary }}</span>
              <span class="queue-meta">
                <span class="chip" :class="statusChip(item.status)">{{ statusLabel(item.status) }}</span>
                <span>{{ relativeTime(item.created_at) }}</span>
              </span>
            </button>
          </div>

          <div v-if="!queueLoading && !queueError && total > pageSize" class="toolbar" style="border-bottom: 0; border-top: 1px solid var(--border)">
            <button class="btn btn-ghost btn-sm" type="button" :disabled="page <= 1 || queueLoading" @click="changePage(page - 1)">{{ t('common.prev') }}</button>
            <span style="color: var(--muted); font-size: 12px">{{ t('common.page') }} {{ page }} / {{ totalPages }}{{ t('common.pageSuffix') }}</span>
            <button class="btn btn-ghost btn-sm" type="button" :disabled="page >= totalPages || queueLoading" @click="changePage(page + 1)">{{ t('common.next') }}</button>
          </div>
        </div>
      </div>

      <div class="col-8">
        <DataState v-if="detailLoading" state="loading" />
        <DataState v-else-if="detailError" state="error" :message="detailError" />
        <DataState
          v-else-if="!detail"
          state="empty"
          :title="t('review.selectTitle')"
          :message="t('review.selectMessage')"
        />
        <div v-else class="panel">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('review.detailTitle') }}</h2>
            <span class="chip" :class="statusChip(detail.status)">{{ statusLabel(detail.status) }}</span>
            <span class="panel-more">{{ itemTypeLabel(detail.item_type) }} · {{ categoryName(detail.category) }}</span>
          </div>

          <div class="panel-body">
            <div class="review-split">
              <section>
                <div class="field">
                  <label for="review-title">{{ t('review.titleLabel') }}</label>
                  <input id="review-title" v-model="title" class="input" type="text" :disabled="acting !== null" />
                </div>
                <div class="field">
                  <label for="review-summary">{{ t('review.summaryLabel') }}</label>
                  <textarea id="review-summary" v-model="summary" class="input" rows="3" :disabled="acting !== null"></textarea>
                </div>
                <div class="field">
                  <label for="review-why">{{ t('review.whyLabel') }}</label>
                  <textarea id="review-why" v-model="whyItMatters" class="input" rows="3" :disabled="acting !== null"></textarea>
                </div>
                <div class="field">
                  <label for="review-body">{{ t('review.bodyLabel') }}</label>
                  <textarea id="review-body" v-model="bodyMd" class="input body-input" rows="12" :disabled="acting !== null"></textarea>
                </div>
                <div class="field">
                  <label for="review-tags">{{ t('review.tagsLabel') }}</label>
                  <input id="review-tags" v-model="tagsText" class="input" type="text" placeholder="llm, agent, testing" :disabled="acting !== null" />
                </div>

                <section class="snapshot">
                  <h3>{{ t('review.snapshot') }}</h3>
                  <dl v-if="hasSnapshot" class="kv">
                    <dt>full_name</dt>
                    <dd>{{ snapshotString('full_name') }}</dd>
                    <dt>stars</dt>
                    <dd>{{ snapshotNumber('stars') }}</dd>
                    <dt>forks</dt>
                    <dd>{{ snapshotNumber('forks') }}</dd>
                    <dt>license</dt>
                    <dd>{{ snapshotString('license') }}</dd>
                    <dt>language</dt>
                    <dd>{{ snapshotString('language') }}</dd>
                    <dt>repository</dt>
                    <dd>
                      <a v-if="repositoryUrl" :href="repositoryUrl" target="_blank" rel="noopener noreferrer">{{ repositoryUrl }}</a>
                      <span v-else>—</span>
                    </dd>
                    <dt>description</dt>
                    <dd>{{ snapshotString('description') }}</dd>
                  </dl>
                  <p v-else class="snapshot-empty">{{ t('review.noSnapshot') }}</p>
                </section>

                <section v-if="detail.source_refs.length" class="sources">
                  <h3>{{ t('review.sources') }}</h3>
                  <div v-for="ref in detail.source_refs" :key="`${ref.name}-${ref.url}`" class="evidence">
                    <a :href="ref.url" target="_blank" rel="noopener noreferrer">{{ ref.name }}</a>
                    <span> · {{ ref.observed_at ? relativeTime(ref.observed_at) : t('review.observedMissing') }}</span>
                  </div>
                </section>

                <div class="action-bar">
                  <button class="btn btn-ghost btn-sm" type="button" :disabled="acting !== null" @click="runAction('save')">
                    {{ acting === 'save' ? t('review.saving') : t('review.save') }}
                  </button>
                  <button class="btn btn-primary btn-sm" type="button" :disabled="acting !== null" @click="runAction('approve')">
                    {{ acting === 'approve' ? t('review.approving') : t('review.approve') }}
                  </button>
                  <button class="btn btn-sm btn-danger" type="button" :disabled="acting !== null" @click="runAction('reject')">
                    {{ acting === 'reject' ? t('review.rejecting') : t('review.reject') }}
                  </button>
                  <button class="btn btn-ghost btn-sm" type="button" :disabled="acting !== null" @click="runAction('archive')">
                    {{ acting === 'archive' ? t('review.archiving') : t('review.archive') }}
                  </button>
                  <input
                    v-model="rejectReason"
                    class="input"
                    type="text"
                    :placeholder="t('review.rejectReasonPlaceholder')"
                    style="flex: 1; min-width: 180px"
                    :disabled="acting !== null"
                  />
                </div>
                <p v-if="actionError" class="action-error" role="alert">{{ actionError }}</p>
                <p v-if="actionNotice" class="action-notice">{{ actionNotice }}</p>
              </section>

              <aside class="ai-evidence">
                <h3>{{ t('review.aiEvidence') }}</h3>
                <dl class="kv">
                  <dt>confidence</dt>
                  <dd>{{ confidenceText(detail.confidence) }}</dd>
                  <dt>ai_generated</dt>
                  <dd>{{ detail.ai_generated ? t('review.yes') : t('review.no') }}</dd>
                  <dt>item_type</dt>
                  <dd>{{ itemTypeLabel(detail.item_type) }}</dd>
                  <dt>status</dt>
                  <dd>{{ statusLabel(detail.status) }}</dd>
                  <dt>category</dt>
                  <dd>{{ categoryName(detail.category) }}</dd>
                  <dt>created</dt>
                  <dd>{{ formatDate(detail.created_at, true) }}</dd>
                </dl>

                <h4 class="audit-heading">{{ t('review.auditLog') }}</h4>
                <DataState v-if="!detail.audit_log.length" state="empty" :title="t('review.auditEmptyTitle')" :message="t('review.auditEmptyMessage')" />
                <ul v-else class="audit-list">
                  <li v-for="(entry, index) in detail.audit_log" :key="`${entry.created_at}-${index}`" class="audit-item">
                    <span class="audit-action">{{ actionLabel(entry.action) }}</span>
                    <span class="audit-time">{{ formatDate(entry.created_at, true) }}</span>
                    <p v-if="entry.reason" class="audit-reason">{{ entry.reason }}</p>
                  </li>
                </ul>
              </aside>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.queue-state {
  border-top: 1px solid var(--border);
}

.queue-list {
  max-height: 560px;
  overflow-y: auto;
  border-top: 1px solid var(--border);
}

.queue-item {
  display: grid;
  gap: 4px;
  width: 100%;
  padding: 11px 16px;
  text-align: left;
  border-bottom: 1px solid var(--border);
  border-left: 2px solid transparent;
  transition: background-color 0.14s ease, border-color 0.14s ease;
}

.queue-item:hover {
  background: var(--surface-2);
}

.queue-item.active {
  background: var(--accent-soft);
  border-left-color: var(--accent);
}

.queue-item:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.queue-title {
  font-size: 13px;
  font-weight: 560;
  color: var(--fg);
  line-height: 1.45;
}

.queue-summary {
  color: var(--muted);
  font-size: 11.5px;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.queue-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 2px;
  color: var(--muted-dim);
  font-size: 11px;
}

.review-split {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr);
  gap: var(--gap);
}

.field {
  display: grid;
  gap: 6px;
  margin-bottom: 12px;
}

.field label {
  color: var(--muted);
  font-size: 11.5px;
}

.field .input {
  width: 100%;
}

textarea.input {
  resize: vertical;
  line-height: 1.6;
}

.body-input {
  font-family: var(--font-mono);
  font-size: 12px;
}

.snapshot,
.sources {
  margin-top: 16px;
  border-top: 1px solid var(--border);
  padding-top: 14px;
}

.snapshot h3,
.sources h3,
.ai-evidence h3 {
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 10px;
}

.snapshot-empty {
  color: var(--muted-dim);
  font-size: 12px;
}

.action-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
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

.action-error {
  margin-top: 8px;
  color: var(--error);
  font-size: 12.5px;
}

.action-notice {
  margin-top: 8px;
  color: var(--success);
  font-size: 12.5px;
}

.ai-evidence {
  border-left: 1px solid var(--border);
  padding-left: var(--gap);
  min-width: 0;
}

.audit-heading {
  margin-top: 20px;
  margin-bottom: 8px;
  font-size: 12.5px;
  color: var(--fg);
}

.audit-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 10px;
}

.audit-item {
  border-top: 1px solid var(--border);
  padding-top: 8px;
  font-size: 12px;
}

.audit-action {
  color: var(--cyan);
  font-weight: 560;
}

.audit-time {
  margin-left: 8px;
  color: var(--muted-dim);
  font-family: var(--font-mono);
  font-size: 10.5px;
}

.audit-reason {
  margin-top: 4px;
  color: var(--muted);
  line-height: 1.5;
  overflow-wrap: anywhere;
}

@media (max-width: 1180px) {
  .review-split {
    grid-template-columns: minmax(0, 1fr);
  }

  .ai-evidence {
    border-left: 0;
    border-top: 1px solid var(--border);
    padding-left: 0;
    padding-top: var(--gap);
  }
}
</style>
