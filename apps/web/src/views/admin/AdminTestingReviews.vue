<script setup lang="ts">
/**
 * Hands-on review admin.
 *
 * Reviews are drafts until publish; the server checks the 800-CJK-character
 * body and returns the exact shortfall, so publication is the only verb that
 * decides whether a draft is ready.
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { adminApi, ApiError } from '@/api/client'
import type { ReviewAdminData, ToolAdminData } from '@/types/api'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import DataState from '@/components/DataState.vue'
import MarkdownBody from '@/components/testing/MarkdownBody.vue'
import { formatDate } from '@/utils/format'
import { t } from '@/utils/i18n'

const VERDICTS = ['worth_trying', 'watch', 'avoid', 'reference'] as const
const STATUSES = ['draft', 'published', 'archived'] as const

interface ReviewDraft {
  title: string
  slug: string
  dek: string
  tool_id: string
  body_md: string
  verdict: string
  tested_at: string
  author: string
  cover_image_url: string
  seo_title: string
  seo_description: string
  status: string
}

interface EnvRow {
  key: string
  value: string
}

type Busy = 'save' | 'publish' | 'archive' | null

const rows = ref<ReviewAdminData[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const loading = ref(true)
const error = ref<string | null>(null)

const tools = ref<ToolAdminData[]>([])
const filters = reactive({ status: '', verdict: '', q: '' })

const editing = ref(false)
const editingId = ref<string | null>(null)
const draft = reactive<ReviewDraft>(blankDraft())
const envRows = ref<EnvRow[]>([])
const acting = ref<Busy>(null)
const formError = ref<string | null>(null)
const notice = ref<string | null>(null)
const actionError = ref<string | null>(null)
const rowBusy = ref<string | null>(null)
const archiveTarget = ref<{ id: string; name: string } | null>(null)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const editingTitle = computed(() => (editingId.value ? t('arev.editTitle') : t('arev.createTitle')))

function blankDraft(): ReviewDraft {
  return {
    title: '',
    slug: '',
    dek: '',
    tool_id: '',
    body_md: '',
    verdict: 'reference',
    tested_at: '',
    author: 'TECH RADAR',
    cover_image_url: '',
    seo_title: '',
    seo_description: '',
    status: 'draft',
  }
}

function fillDraft(review: ReviewAdminData) {
  Object.assign(draft, {
    title: review.title,
    slug: review.slug,
    dek: review.dek ?? '',
    tool_id: review.tool_id ?? '',
    body_md: review.body_md,
    verdict: review.verdict,
    tested_at: review.tested_at ?? '',
    author: review.author,
    cover_image_url: review.cover_image_url ?? '',
    seo_title: review.seo_title ?? '',
    seo_description: review.seo_description ?? '',
    status: review.status,
  })
  envRows.value = Object.entries(review.test_env ?? {}).map(([key, value]) => ({
    key,
    value: value === null || value === undefined ? '' : String(value),
  }))
}

function applyReview(review: ReviewAdminData) {
  fillDraft(review)
  editingId.value = review.id
}

function openCreate() {
  editing.value = true
  editingId.value = null
  Object.assign(draft, blankDraft())
  envRows.value = []
  formError.value = null
  notice.value = null
}

function openEdit(review: ReviewAdminData) {
  editing.value = true
  editingId.value = review.id
  fillDraft(review)
  formError.value = null
  notice.value = null
}

function closeEditor() {
  if (acting.value) return
  editing.value = false
  editingId.value = null
  formError.value = null
}

function nullable(value: string): string | null {
  const text = value.trim()
  return text ? text : null
}

function testEnv(): Record<string, string> {
  const env: Record<string, string> = {}
  for (const row of envRows.value) {
    const key = row.key.trim()
    if (!key) continue
    env[key] = row.value
  }
  return env
}

function payload(): Record<string, unknown> {
  return {
    title: draft.title.trim(),
    slug: draft.slug.trim(),
    dek: nullable(draft.dek),
    tool_id: nullable(draft.tool_id),
    body_md: draft.body_md,
    verdict: draft.verdict,
    tested_at: nullable(draft.tested_at),
    test_env: testEnv(),
    author: draft.author.trim() || 'TECH RADAR',
    cover_image_url: nullable(draft.cover_image_url),
    seo_title: nullable(draft.seo_title),
    seo_description: nullable(draft.seo_description),
  }
}

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await adminApi.testingReviewList({
      status: filters.status || undefined,
      verdict: filters.verdict || undefined,
      q: filters.q.trim() || undefined,
      page: page.value,
      page_size: pageSize,
    })
    rows.value = res.data
    total.value = res.meta?.total ?? res.data.length
    if (editingId.value) {
      const updated = res.data.find((row) => row.id === editingId.value)
      if (updated) applyReview(updated)
    }
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('arev.loadFailed')
  } finally {
    loading.value = false
  }
}

async function loadTools() {
  const collected: ToolAdminData[] = []
  try {
    for (let current = 1; current <= 10; current += 1) {
      const res = await adminApi.testingToolList({ page: current, page_size: 100 })
      collected.push(...res.data)
      if (res.data.length < 100) break
    }
    tools.value = collected
  } catch {
    tools.value = []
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

function addEnv() {
  envRows.value.push({ key: '', value: '' })
}

function removeEnv(index: number) {
  envRows.value.splice(index, 1)
}

async function save() {
  if (acting.value) return
  acting.value = 'save'
  formError.value = null
  notice.value = null
  try {
    const body = payload()
    if (editingId.value) {
      const res = await adminApi.patchTestingReview(editingId.value, { ...body, status: draft.status })
      applyReview(res.data)
    } else {
      const chosenStatus = draft.status
      const res = await adminApi.createTestingReview(body)
      applyReview(res.data)
      // ReviewIn has no status; honour a non-draft choice right after creation.
      if (chosenStatus !== 'draft') {
        const patched = await adminApi.patchTestingReview(res.data.id, { status: chosenStatus })
        applyReview(patched.data)
      }
    }
    notice.value = t('ach.saved')
    await load()
  } catch (err) {
    formError.value = err instanceof ApiError ? err.message : t('arev.actionFailed')
  } finally {
    acting.value = null
  }
}

async function publishCurrent() {
  if (!editingId.value || acting.value) return
  formError.value = null
  notice.value = null
  acting.value = 'publish'
  try {
    const res = await adminApi.publishTestingReview(editingId.value)
    applyReview(res.data)
    notice.value = t('arev.published')
    await load()
  } catch (err) {
    // REVIEW_NOT_READY lists the shortfall; show the server text as-is.
    formError.value = err instanceof ApiError ? err.message : t('arev.publishFailed')
  } finally {
    acting.value = null
  }
}

async function publishRow(review: ReviewAdminData) {
  if (rowBusy.value) return
  rowBusy.value = `${review.id}:publish`
  actionError.value = null
  try {
    await adminApi.publishTestingReview(review.id)
    notice.value = `${t('arev.published')} · ${review.title}`
    await load()
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : t('arev.publishFailed')
  } finally {
    rowBusy.value = null
  }
}

function askArchive(review: { id: string; name: string }) {
  archiveTarget.value = review
}

async function confirmArchive() {
  const target = archiveTarget.value
  if (!target || acting.value) return
  acting.value = 'archive'
  actionError.value = null
  try {
    await adminApi.patchTestingReview(target.id, { status: 'archived' })
    archiveTarget.value = null
    notice.value = `${t('arev.archived')} · ${target.name}`
    await load()
    if (target.id === editingId.value) {
      const match = rows.value.find((row) => row.id === target.id)
      if (match) applyReview(match)
    }
  } catch (err) {
    archiveTarget.value = null
    actionError.value = err instanceof ApiError ? err.message : t('arev.actionFailed')
  } finally {
    acting.value = null
  }
}

function statusLabel(status: string): string {
  const key = `ach.status.${status}`
  const text = t(key)
  return text === key ? status : text
}

function statusChip(status: string): string {
  if (status === 'published') return 'success'
  if (status === 'archived') return ''
  return 'warning'
}

const toolChoices = computed<{ id: string; name: string }[]>(() => {
  const options = tools.value.map((tool) => ({ id: tool.id, name: tool.name }))
  if (draft.tool_id && !options.some((option) => option.id === draft.tool_id)) {
    const known = rows.value.find((row) => row.id === editingId.value)?.tool_name
    options.unshift({ id: draft.tool_id, name: known ?? draft.tool_id })
  }
  return options
})

onMounted(() => {
  load()
  loadTools()
})
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('arev.title') }}</h1>
        <p class="page-sub">{{ t('arev.subtitle') }}</p>
      </div>
      <button class="btn btn-primary btn-sm" type="button" @click="openCreate">{{ t('arev.new') }}</button>
    </header>

    <p v-if="actionError" class="action-error" role="alert">{{ actionError }}</p>
    <p v-if="notice && !editing" class="action-notice" role="status">{{ notice }}</p>

    <section class="panel">
      <div class="toolbar">
        <input
          v-model="filters.q"
          class="input"
          type="search"
          :placeholder="t('arev.search')"
          style="min-width: 200px"
          @keyup.enter="applyFilters"
        />
        <select v-model="filters.status" class="select" :aria-label="t('arev.filterStatus')" @change="applyFilters">
          <option value="">{{ t('ach.all') }}</option>
          <option v-for="status in STATUSES" :key="status" :value="status">{{ statusLabel(status) }}</option>
        </select>
        <select v-model="filters.verdict" class="select" :aria-label="t('arev.filterVerdict')" @change="applyFilters">
          <option value="">{{ t('arev.filterVerdict') }}</option>
          <option v-for="verdict in VERDICTS" :key="verdict" :value="verdict">{{ t(`verdict.${verdict}`) }}</option>
        </select>
        <button class="btn btn-ghost btn-sm" type="button" @click="applyFilters">{{ t('asub.apply') }}</button>
        <span class="muted" style="margin-left: auto">{{ total }} {{ t('common.items') }}</span>
      </div>

      <DataState v-if="loading" state="loading" />
      <DataState v-else-if="error" state="error" :message="error" />
      <DataState
        v-else-if="!rows.length"
        state="empty"
        :title="t('arev.emptyTitle')"
        :message="t('arev.emptyMessage')"
      />
      <div v-else class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>{{ t('arev.colTitle') }}</th>
              <th>{{ t('arev.colTool') }}</th>
              <th>{{ t('arev.colVerdict') }}</th>
              <th>{{ t('arev.colTested') }}</th>
              <th>{{ t('arev.colStatus') }}</th>
              <th>{{ t('arev.colPublished') }}</th>
              <th>{{ t('ach.actions') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.id">
              <td>
                <div class="name-cell">
                  <span class="item-name">{{ row.title }}</span>
                  <span class="mono muted">{{ row.slug }}</span>
                </div>
              </td>
              <td>{{ row.tool_name ?? '—' }}</td>
              <td><span class="chip">{{ t(`verdict.${row.verdict}`) }}</span></td>
              <td class="nowrap">{{ row.tested_at ? formatDate(row.tested_at) : '—' }}</td>
              <td><span class="chip" :class="statusChip(row.status)">{{ statusLabel(row.status) }}</span></td>
              <td class="nowrap">{{ row.published_at ? formatDate(row.published_at, true) : '—' }}</td>
              <td>
                <div class="row-actions">
                  <button class="btn btn-ghost btn-sm" type="button" @click="openEdit(row)">{{ t('ach.edit') }}</button>
                  <button
                    v-if="row.status !== 'published'"
                    class="btn btn-primary btn-sm"
                    type="button"
                    :disabled="rowBusy !== null"
                    @click="publishRow(row)"
                  >
                    {{ rowBusy === `${row.id}:publish` ? t('ach.publishing') : t('ach.publish') }}
                  </button>
                  <button
                    v-if="row.status !== 'archived'"
                    class="btn btn-sm btn-danger"
                    type="button"
                    :disabled="rowBusy !== null || acting !== null"
                    @click="askArchive({ id: row.id, name: row.title })"
                  >
                    {{ t('ach.archive') }}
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

    <section v-if="editing" class="panel editor">
      <div class="panel-head">
        <h2 class="panel-title">{{ editingTitle }}</h2>
        <span v-if="editingId" class="chip">{{ statusLabel(draft.status) }}</span>
        <button class="btn btn-ghost btn-sm panel-more" type="button" :disabled="acting !== null" @click="closeEditor">
          {{ t('common.cancel') }}
        </button>
      </div>
      <div class="panel-body">
        <p v-if="formError" class="form-error" role="alert">{{ formError }}</p>
        <p v-if="notice" class="action-notice" role="status">{{ notice }}</p>
        <p class="hint">{{ t('arev.publishHint') }}</p>

        <div class="field">
          <label for="review-title">{{ t('arev.titleField') }}</label>
          <input id="review-title" v-model="draft.title" class="input" type="text" :disabled="acting !== null" />
        </div>
        <div class="field">
          <label for="review-slug">{{ t('arev.slug') }}</label>
          <input id="review-slug" v-model="draft.slug" class="input mono" type="text" :disabled="acting !== null" />
        </div>
        <div class="field">
          <label for="review-dek">{{ t('arev.dek') }}</label>
          <textarea id="review-dek" v-model="draft.dek" class="input" rows="2" :disabled="acting !== null"></textarea>
        </div>
        <div class="field">
          <label for="review-tool">{{ t('arev.tool') }}</label>
          <select id="review-tool" v-model="draft.tool_id" class="select" :disabled="acting !== null">
            <option value="">{{ t('arev.noTool') }}</option>
            <option v-for="option in toolChoices" :key="option.id" :value="option.id">{{ option.name }}</option>
          </select>
        </div>

        <div class="field">
          <label for="review-body">{{ t('arev.body') }}</label>
          <textarea id="review-body" v-model="draft.body_md" class="input body-input" rows="16" :disabled="acting !== null"></textarea>
        </div>
        <div class="preview">
          <MarkdownBody v-if="draft.body_md.trim()" :text="draft.body_md" />
          <p v-else class="muted">{{ t('arev.noPreview') }}</p>
        </div>

        <div class="field">
          <label for="review-verdict">{{ t('arev.verdict') }}</label>
          <select id="review-verdict" v-model="draft.verdict" class="select" :disabled="acting !== null">
            <option v-for="verdict in VERDICTS" :key="verdict" :value="verdict">{{ t(`verdict.${verdict}`) }}</option>
          </select>
        </div>
        <div class="field">
          <label for="review-tested">{{ t('arev.testedAt') }}</label>
          <input id="review-tested" v-model="draft.tested_at" class="input" type="date" :disabled="acting !== null" />
        </div>

        <div class="field">
          <label>{{ t('arev.env') }}</label>
          <div v-for="(row, index) in envRows" :key="index" class="env-row">
            <input v-model="row.key" class="input mono" type="text" :placeholder="t('arev.envKey')" :disabled="acting !== null" />
            <input v-model="row.value" class="input" type="text" :placeholder="t('arev.envValue')" :disabled="acting !== null" />
            <button class="btn btn-ghost btn-sm" type="button" :disabled="acting !== null" @click="removeEnv(index)">
              {{ t('arev.removeEnv') }}
            </button>
          </div>
          <button class="btn btn-ghost btn-sm add-row" type="button" :disabled="acting !== null" @click="addEnv">
            {{ t('arev.addEnv') }}
          </button>
        </div>

        <div class="field">
          <label for="review-author">{{ t('arev.author') }}</label>
          <input id="review-author" v-model="draft.author" class="input" type="text" :disabled="acting !== null" />
        </div>
        <div class="field">
          <label for="review-cover">{{ t('arev.cover') }}</label>
          <input id="review-cover" v-model="draft.cover_image_url" class="input mono" type="url" :disabled="acting !== null" />
        </div>
        <div class="field">
          <label for="review-seo-title">{{ t('arev.seoTitle') }}</label>
          <input id="review-seo-title" v-model="draft.seo_title" class="input" type="text" :disabled="acting !== null" />
        </div>
        <div class="field">
          <label for="review-seo-description">{{ t('arev.seoDescription') }}</label>
          <textarea id="review-seo-description" v-model="draft.seo_description" class="input" rows="3" :disabled="acting !== null"></textarea>
        </div>
        <div class="field">
          <label for="review-status">{{ t('arev.status') }}</label>
          <select id="review-status" v-model="draft.status" class="select" :disabled="acting !== null">
            <option v-for="status in STATUSES" :key="status" :value="status">{{ statusLabel(status) }}</option>
          </select>
        </div>

        <div class="action-bar">
          <button class="btn btn-primary btn-sm" type="button" :disabled="acting !== null" @click="save">
            {{ acting === 'save' ? t('ach.saving') : t('ach.save') }}
          </button>
          <button
            class="btn btn-sm btn-success"
            type="button"
            :disabled="!editingId || acting !== null"
            @click="publishCurrent"
          >
            {{ acting === 'publish' ? t('ach.publishing') : t('ach.publish') }}
          </button>
          <button
            class="btn btn-sm btn-danger"
            type="button"
            :disabled="!editingId || acting !== null || draft.status === 'archived'"
            @click="editingId && askArchive({ id: editingId, name: draft.title })"
          >
            {{ acting === 'archive' ? t('ach.archiving') : t('ach.archive') }}
          </button>
        </div>
      </div>
    </section>

    <ConfirmDialog
      :open="archiveTarget !== null"
      :title="t('arev.confirmArchiveTitle')"
      :body="`${t('arev.confirmArchiveBody')} ${archiveTarget?.name ?? ''}`"
      :confirm-label="t('ach.archive')"
      :busy="acting === 'archive'"
      danger
      @cancel="archiveTarget = null"
      @confirm="confirmArchive"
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

.name-cell {
  display: grid;
  gap: 2px;
  max-width: 320px;
}

.item-name {
  color: var(--fg);
  font-weight: 560;
}

.table {
  min-width: 980px;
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

.editor {
  margin-top: var(--gap);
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

.field .input,
.field .select {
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

.preview {
  border: 1px dashed var(--border);
  border-radius: var(--radius);
  padding: 12px 14px;
  background: var(--bg-deep);
  max-height: 320px;
  overflow: auto;
  margin-bottom: 12px;
}

.env-row {
  display: grid;
  grid-template-columns: minmax(0, 0.8fr) minmax(0, 1.2fr) auto;
  gap: 8px;
  align-items: center;
}

.add-row {
  justify-self: start;
}

.hint {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.6;
  margin-bottom: 8px;
}

.form-error {
  color: var(--error);
  font-size: 12.5px;
  line-height: 1.6;
  margin-bottom: 8px;
  white-space: pre-wrap;
}

.action-error {
  margin-bottom: 12px;
  color: var(--error);
  font-size: 12.5px;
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

@media (max-width: 900px) {
  .env-row {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
