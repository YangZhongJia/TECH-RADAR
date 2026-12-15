<script setup lang="ts">
/**
 * Testing-tool library admin.
 *
 * The list carries every editable field already, so selecting a row opens the
 * editor without a second fetch. Publication is its own verb: the server owns
 * the threshold checks and its refusal is shown word for word, because the
 * operator needs the exact missing field, not a paraphrase.
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { adminApi, api, ApiError } from '@/api/client'
import type { TestingCategoryCount, ToolAdminData, ToolFeature } from '@/types/api'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import DataState from '@/components/DataState.vue'
import MarkdownBody from '@/components/testing/MarkdownBody.vue'
import { formatDate } from '@/utils/format'
import { t } from '@/utils/i18n'

const VERDICTS = ['worth_trying', 'watch', 'avoid', 'reference'] as const
const PRICING = ['open_source', 'free', 'freemium', 'paid', 'enterprise', 'unknown'] as const
const DEPLOYMENTS = ['saas', 'self_hosted', 'hybrid', 'unknown'] as const
const STATUSES = ['draft', 'published', 'archived'] as const

interface ToolDraft {
  name: string
  slug: string
  vendor: string
  website_url: string
  repo_url: string
  project_id: string
  logo_url: string
  category_key: string
  summary_zh: string
  summary_en: string
  description_md_zh: string
  description_md_en: string
  pricing_model: string
  price_note: string
  deployment: string
  features: ToolFeature[]
  pros: string
  cons: string
  best_for: string
  not_for: string
  editor_score: string
  verdict: string
  tested_at: string
  last_verified_at: string
  status: string
  featured_rank: string
  sponsor_label: string
  seo_title: string
  seo_description: string
}

type Busy = 'save' | 'publish' | 'archive' | 'verify' | null

const rows = ref<ToolAdminData[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const loading = ref(true)
const error = ref<string | null>(null)

const categories = ref<TestingCategoryCount[]>([])
const filters = reactive({
  status: '',
  category: '',
  verdict: '',
  pricing: '',
  deployment: '',
  q: '',
})

const editing = ref(false)
const editingId = ref<string | null>(null)
const draft = reactive<ToolDraft>(blankDraft())
const acting = ref<Busy>(null)
const formError = ref<string | null>(null)
const notice = ref<string | null>(null)
const actionError = ref<string | null>(null)
const rowBusy = ref<string | null>(null)
const archiveTarget = ref<{ id: string; name: string } | null>(null)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const editingTitle = computed(() => (editingId.value ? t('atools.editTitle') : t('atools.createTitle')))

function blankDraft(): ToolDraft {
  return {
    name: '',
    slug: '',
    vendor: '',
    website_url: 'https://',
    repo_url: '',
    project_id: '',
    logo_url: '',
    category_key: '',
    summary_zh: '',
    summary_en: '',
    description_md_zh: '',
    description_md_en: '',
    pricing_model: 'unknown',
    price_note: '',
    deployment: 'unknown',
    features: [],
    pros: '',
    cons: '',
    best_for: '',
    not_for: '',
    editor_score: '',
    verdict: 'watch',
    tested_at: '',
    last_verified_at: '',
    status: 'draft',
    featured_rank: '',
    sponsor_label: '',
    seo_title: '',
    seo_description: '',
  }
}

function fillDraft(tool: ToolAdminData) {
  Object.assign(draft, {
    name: tool.name,
    slug: tool.slug,
    vendor: tool.vendor ?? '',
    website_url: tool.website_url,
    repo_url: tool.repo_url ?? '',
    project_id: tool.project_id ?? '',
    logo_url: tool.logo_url ?? '',
    category_key: tool.category_key,
    summary_zh: tool.summary_zh,
    summary_en: tool.summary_en ?? '',
    description_md_zh: tool.description_md_zh,
    description_md_en: tool.description_md_en ?? '',
    pricing_model: tool.pricing_model,
    price_note: tool.price_note ?? '',
    deployment: tool.deployment,
    features: tool.features.map((feature) => ({ ...feature })),
    pros: tool.pros.join('\n'),
    cons: tool.cons.join('\n'),
    best_for: tool.best_for.join('\n'),
    not_for: tool.not_for.join('\n'),
    editor_score: tool.editor_score === null ? '' : String(tool.editor_score),
    verdict: tool.verdict,
    tested_at: tool.tested_at ?? '',
    last_verified_at: tool.last_verified_at ?? '',
    status: tool.status,
    featured_rank: tool.featured_rank === null ? '' : String(tool.featured_rank),
    sponsor_label: tool.sponsor_label ?? '',
    seo_title: tool.seo_title ?? '',
    seo_description: tool.seo_description ?? '',
  })
}

function applyTool(tool: ToolAdminData) {
  fillDraft(tool)
  editingId.value = tool.id
}

function openCreate() {
  editing.value = true
  editingId.value = null
  Object.assign(draft, blankDraft())
  formError.value = null
  notice.value = null
}

function openEdit(tool: ToolAdminData) {
  editing.value = true
  editingId.value = tool.id
  fillDraft(tool)
  formError.value = null
  notice.value = null
}

function closeEditor() {
  if (acting.value) return
  editing.value = false
  editingId.value = null
  formError.value = null
}

function lines(value: string): string[] {
  return value
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
}

function nullable(value: string): string | null {
  const text = value.trim()
  return text ? text : null
}

function numberOrNull(value: string): number | null {
  const text = value.trim()
  if (!text) return null
  const parsed = Number(text)
  return Number.isFinite(parsed) ? parsed : null
}

function payload(): Record<string, unknown> {
  return {
    name: draft.name.trim(),
    slug: draft.slug.trim(),
    vendor: nullable(draft.vendor),
    website_url: draft.website_url.trim(),
    repo_url: nullable(draft.repo_url),
    project_id: nullable(draft.project_id),
    logo_url: nullable(draft.logo_url),
    category_key: draft.category_key,
    summary_zh: draft.summary_zh.trim(),
    summary_en: nullable(draft.summary_en),
    description_md_zh: draft.description_md_zh,
    description_md_en: nullable(draft.description_md_en),
    pricing_model: draft.pricing_model,
    price_note: nullable(draft.price_note),
    deployment: draft.deployment,
    features: draft.features
      .filter((feature) => feature.title.trim())
      .map((feature) => ({ title: feature.title.trim(), body: feature.body })),
    pros: lines(draft.pros),
    cons: lines(draft.cons),
    best_for: lines(draft.best_for),
    not_for: lines(draft.not_for),
    editor_score: numberOrNull(draft.editor_score),
    verdict: draft.verdict,
    tested_at: nullable(draft.tested_at),
    last_verified_at: nullable(draft.last_verified_at),
    featured_rank: numberOrNull(draft.featured_rank),
    sponsor_label: nullable(draft.sponsor_label),
    seo_title: nullable(draft.seo_title),
    seo_description: nullable(draft.seo_description),
  }
}

async function loadCategories() {
  try {
    const res = await api.testingCategories()
    categories.value = res.data
    if (!draft.category_key && res.data.length) draft.category_key = res.data[0].key
  } catch {
    categories.value = []
  }
}

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await adminApi.testingToolList({
      status: filters.status || undefined,
      category: filters.category || undefined,
      verdict: filters.verdict ? [filters.verdict] : undefined,
      pricing: filters.pricing ? [filters.pricing] : undefined,
      deployment: filters.deployment ? [filters.deployment] : undefined,
      q: filters.q.trim() || undefined,
      page: page.value,
      page_size: pageSize,
    })
    rows.value = res.data
    total.value = res.meta?.total ?? res.data.length
    if (editingId.value) {
      const updated = res.data.find((row) => row.id === editingId.value)
      if (updated) applyTool(updated)
    }
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('atools.loadFailed')
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  page.value = 1
  load()
}

function resetFilters() {
  Object.assign(filters, { status: '', category: '', verdict: '', pricing: '', deployment: '', q: '' })
  applyFilters()
}

function changePage(next: number) {
  page.value = Math.min(Math.max(1, next), totalPages.value)
  load()
}

function addFeature() {
  draft.features.push({ title: '', body: '' })
}

function removeFeature(index: number) {
  draft.features.splice(index, 1)
}

async function save() {
  if (acting.value) return
  acting.value = 'save'
  formError.value = null
  notice.value = null
  try {
    const body = payload()
    if (editingId.value) {
      const res = await adminApi.patchTestingTool(editingId.value, { ...body, status: draft.status })
      applyTool(res.data)
      notice.value = t('ach.saved')
    } else {
      const chosenStatus = draft.status
      const res = await adminApi.createTestingTool(body)
      applyTool(res.data)
      // ToolIn has no status; honour a non-draft choice right after creation.
      if (chosenStatus !== 'draft') {
        const patched = await adminApi.patchTestingTool(res.data.id, { status: chosenStatus })
        applyTool(patched.data)
      }
      notice.value = t('ach.saved')
    }
    await load()
  } catch (err) {
    formError.value = err instanceof ApiError ? err.message : t('atools.actionFailed')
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
    const res = await adminApi.publishTestingTool(editingId.value)
    applyTool(res.data)
    notice.value = t('atools.published')
    await load()
  } catch (err) {
    // TOOL_NOT_READY carries the missing-field list; show it verbatim.
    formError.value = err instanceof ApiError ? err.message : t('atools.publishFailed')
  } finally {
    acting.value = null
  }
}

async function publishRow(tool: ToolAdminData) {
  if (rowBusy.value) return
  rowBusy.value = `${tool.id}:publish`
  actionError.value = null
  try {
    await adminApi.publishTestingTool(tool.id)
    notice.value = `${t('atools.published')} · ${tool.name}`
    if (tool.id === editingId.value) {
      const res = await adminApi.testingTool(tool.id)
      applyTool(res.data)
    }
    await load()
  } catch (err) {
    actionError.value = err instanceof ApiError ? err.message : t('atools.publishFailed')
  } finally {
    rowBusy.value = null
  }
}

function askArchive(tool: { id: string; name: string }) {
  archiveTarget.value = tool
}

async function confirmArchive() {
  const target = archiveTarget.value
  if (!target || acting.value) return
  acting.value = 'archive'
  actionError.value = null
  try {
    await adminApi.archiveTestingTool(target.id)
    archiveTarget.value = null
    notice.value = `${t('atools.archived')} · ${target.name}`
    if (target.id === editingId.value) {
      const res = await adminApi.testingTool(target.id)
      applyTool(res.data)
    }
    await load()
  } catch (err) {
    archiveTarget.value = null
    actionError.value = err instanceof ApiError ? err.message : t('atools.actionFailed')
  } finally {
    acting.value = null
  }
}

async function verifyToday() {
  if (!editingId.value || acting.value) return
  formError.value = null
  acting.value = 'verify'
  try {
    const res = await adminApi.verifyTestingTool(editingId.value)
    applyTool(res.data)
    notice.value = t('atools.verified')
  } catch (err) {
    formError.value = err instanceof ApiError ? err.message : t('atools.verifyFailed')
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

onMounted(() => {
  loadCategories()
  load()
})
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('atools.title') }}</h1>
        <p class="page-sub">{{ t('atools.subtitle') }}</p>
      </div>
      <button class="btn btn-primary btn-sm" type="button" @click="openCreate">{{ t('atools.new') }}</button>
    </header>

    <p v-if="actionError" class="action-error" role="alert">{{ actionError }}</p>
    <p v-if="notice && !editing" class="action-notice" role="status">{{ notice }}</p>

    <section class="panel">
      <div class="toolbar">
        <input
          v-model="filters.q"
          class="input"
          type="search"
          :placeholder="t('atools.search')"
          style="min-width: 200px"
          @keyup.enter="applyFilters"
        />
        <select v-model="filters.status" class="select" :aria-label="t('atools.filterStatus')" @change="applyFilters">
          <option value="">{{ t('ach.all') }}</option>
          <option v-for="status in STATUSES" :key="status" :value="status">{{ statusLabel(status) }}</option>
        </select>
        <select v-model="filters.category" class="select" :aria-label="t('atools.filterCategory')" @change="applyFilters">
          <option value="">{{ t('common.allCategories') }}</option>
          <option v-for="category in categories" :key="category.key" :value="category.key">{{ category.name }}</option>
        </select>
        <select v-model="filters.verdict" class="select" :aria-label="t('atools.filterVerdict')" @change="applyFilters">
          <option value="">{{ t('atools.filterVerdict') }}</option>
          <option v-for="verdict in VERDICTS" :key="verdict" :value="verdict">{{ t(`verdict.${verdict}`) }}</option>
        </select>
        <select v-model="filters.pricing" class="select" :aria-label="t('atools.filterPricing')" @change="applyFilters">
          <option value="">{{ t('atools.filterPricing') }}</option>
          <option v-for="pricing in PRICING" :key="pricing" :value="pricing">{{ t(`pricing.${pricing}`) }}</option>
        </select>
        <select v-model="filters.deployment" class="select" :aria-label="t('atools.filterDeployment')" @change="applyFilters">
          <option value="">{{ t('atools.filterDeployment') }}</option>
          <option v-for="deployment in DEPLOYMENTS" :key="deployment" :value="deployment">{{ t(`deploy.${deployment}`) }}</option>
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
        :title="t('atools.emptyTitle')"
        :message="t('atools.emptyMessage')"
      />
      <div v-else class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>{{ t('atools.colName') }}</th>
              <th>{{ t('atools.colCategory') }}</th>
              <th>{{ t('atools.colVerdict') }}</th>
              <th class="num">{{ t('atools.colScore') }}</th>
              <th>{{ t('atools.colPricing') }}</th>
              <th>{{ t('atools.colDeployment') }}</th>
              <th>{{ t('atools.colStatus') }}</th>
              <th>{{ t('atools.colVerified') }}</th>
              <th>{{ t('atools.colUpdated') }}</th>
              <th>{{ t('ach.actions') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.id">
              <td>
                <div class="name-cell">
                  <span class="item-name">{{ row.name }}</span>
                  <span class="mono muted">{{ row.slug }}</span>
                </div>
              </td>
              <td>{{ row.category_name }}</td>
              <td><span class="chip">{{ t(`verdict.${row.verdict}`) }}</span></td>
              <td class="num">{{ row.editor_score ?? '—' }}</td>
              <td>{{ t(`pricing.${row.pricing_model}`) }}</td>
              <td>{{ t(`deploy.${row.deployment}`) }}</td>
              <td><span class="chip" :class="statusChip(row.status)">{{ statusLabel(row.status) }}</span></td>
              <td class="nowrap">{{ row.last_verified_at ? formatDate(row.last_verified_at) : '—' }}</td>
              <td class="nowrap">{{ formatDate(row.updated_at, true) }}</td>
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
                    @click="askArchive(row)"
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
        <p class="hint">{{ t('atools.publishHint') }}</p>

        <section class="form-section">
          <h3>{{ t('atools.sectionBasics') }}</h3>
          <div class="field">
            <label for="tool-name">{{ t('atools.name') }}</label>
            <input id="tool-name" v-model="draft.name" class="input" type="text" :disabled="acting !== null" />
          </div>
          <div class="field">
            <label for="tool-slug">{{ t('atools.slug') }}</label>
            <input id="tool-slug" v-model="draft.slug" class="input mono" type="text" :disabled="acting !== null" />
          </div>
          <div class="field">
            <label for="tool-vendor">{{ t('atools.vendor') }}</label>
            <input id="tool-vendor" v-model="draft.vendor" class="input" type="text" :disabled="acting !== null" />
          </div>
          <div class="field">
            <label for="tool-website">{{ t('atools.website') }}</label>
            <input id="tool-website" v-model="draft.website_url" class="input mono" type="url" :disabled="acting !== null" />
          </div>
          <div class="field">
            <label for="tool-repo">{{ t('atools.repo') }}</label>
            <input id="tool-repo" v-model="draft.repo_url" class="input mono" type="url" :disabled="acting !== null" />
          </div>
          <div class="field">
            <label for="tool-project">{{ t('atools.projectId') }}</label>
            <input id="tool-project" v-model="draft.project_id" class="input mono" type="text" :disabled="acting !== null" />
          </div>
          <div class="field">
            <label for="tool-logo">{{ t('atools.logo') }}</label>
            <input id="tool-logo" v-model="draft.logo_url" class="input mono" type="url" :disabled="acting !== null" />
          </div>
          <div class="field">
            <label for="tool-category">{{ t('atools.category') }}</label>
            <select id="tool-category" v-model="draft.category_key" class="select" :disabled="acting !== null">
              <option value="" disabled>{{ t('common.allCategories') }}</option>
              <option v-for="category in categories" :key="category.key" :value="category.key">{{ category.name }}</option>
            </select>
          </div>
        </section>

        <section class="form-section">
          <h3>{{ t('atools.sectionSummary') }}</h3>
          <div class="field">
            <label for="tool-summary-zh">{{ t('atools.summaryZh') }}</label>
            <textarea id="tool-summary-zh" v-model="draft.summary_zh" class="input" rows="3" :disabled="acting !== null"></textarea>
          </div>
          <div class="field">
            <label for="tool-summary-en">{{ t('atools.summaryEn') }}</label>
            <textarea id="tool-summary-en" v-model="draft.summary_en" class="input" rows="3" :disabled="acting !== null"></textarea>
          </div>
        </section>

        <section class="form-section">
          <h3>{{ t('atools.sectionBody') }}</h3>
          <div class="field">
            <label for="tool-body-zh">{{ t('atools.bodyZh') }}</label>
            <textarea id="tool-body-zh" v-model="draft.description_md_zh" class="input body-input" rows="12" :disabled="acting !== null"></textarea>
          </div>
          <div class="preview">
            <MarkdownBody v-if="draft.description_md_zh.trim()" :text="draft.description_md_zh" />
            <p v-else class="muted">{{ t('atools.noPreview') }}</p>
          </div>
          <div class="field">
            <label for="tool-body-en">{{ t('atools.bodyEn') }}</label>
            <textarea id="tool-body-en" v-model="draft.description_md_en" class="input body-input" rows="8" :disabled="acting !== null"></textarea>
          </div>
          <div class="preview">
            <MarkdownBody v-if="draft.description_md_en.trim()" :text="draft.description_md_en" />
            <p v-else class="muted">{{ t('atools.noPreview') }}</p>
          </div>
        </section>

        <section class="form-section">
          <h3>{{ t('atools.sectionCommercial') }}</h3>
          <div class="field">
            <label for="tool-pricing">{{ t('atools.pricing') }}</label>
            <select id="tool-pricing" v-model="draft.pricing_model" class="select" :disabled="acting !== null">
              <option v-for="pricing in PRICING" :key="pricing" :value="pricing">{{ t(`pricing.${pricing}`) }}</option>
            </select>
          </div>
          <div class="field">
            <label for="tool-price-note">{{ t('atools.priceNote') }}</label>
            <input id="tool-price-note" v-model="draft.price_note" class="input" type="text" :disabled="acting !== null" />
          </div>
          <div class="field">
            <label for="tool-deployment">{{ t('atools.deployment') }}</label>
            <select id="tool-deployment" v-model="draft.deployment" class="select" :disabled="acting !== null">
              <option v-for="deployment in DEPLOYMENTS" :key="deployment" :value="deployment">{{ t(`deploy.${deployment}`) }}</option>
            </select>
          </div>
        </section>

        <section class="form-section">
          <h3>{{ t('atools.sectionStructured') }}</h3>
          <div class="field">
            <label>{{ t('atools.features') }}</label>
            <div v-for="(feature, index) in draft.features" :key="index" class="feature-row">
              <input v-model="feature.title" class="input" type="text" :placeholder="t('atools.featureTitle')" :disabled="acting !== null" />
              <input v-model="feature.body" class="input" type="text" :placeholder="t('atools.featureBody')" :disabled="acting !== null" />
              <button class="btn btn-ghost btn-sm" type="button" :disabled="acting !== null" @click="removeFeature(index)">
                {{ t('atools.removeFeature') }}
              </button>
            </div>
            <button class="btn btn-ghost btn-sm add-row" type="button" :disabled="acting !== null" @click="addFeature">
              {{ t('atools.addFeature') }}
            </button>
          </div>
          <div class="field">
            <label for="tool-pros">{{ t('atools.pros') }}</label>
            <textarea id="tool-pros" v-model="draft.pros" class="input" rows="4" :disabled="acting !== null"></textarea>
          </div>
          <div class="field">
            <label for="tool-cons">{{ t('atools.cons') }}</label>
            <textarea id="tool-cons" v-model="draft.cons" class="input" rows="4" :disabled="acting !== null"></textarea>
          </div>
          <div class="field">
            <label for="tool-best">{{ t('atools.bestFor') }}</label>
            <textarea id="tool-best" v-model="draft.best_for" class="input" rows="3" :disabled="acting !== null"></textarea>
          </div>
          <div class="field">
            <label for="tool-not">{{ t('atools.notFor') }}</label>
            <textarea id="tool-not" v-model="draft.not_for" class="input" rows="3" :disabled="acting !== null"></textarea>
          </div>
        </section>

        <section class="form-section">
          <h3>{{ t('atools.sectionVerdict') }}</h3>
          <div class="field">
            <label for="tool-score">{{ t('atools.score') }}</label>
            <input id="tool-score" v-model="draft.editor_score" class="input" type="number" min="0" max="100" step="0.1" :disabled="acting !== null" />
          </div>
          <div class="field">
            <label for="tool-verdict">{{ t('atools.verdict') }}</label>
            <select id="tool-verdict" v-model="draft.verdict" class="select" :disabled="acting !== null">
              <option v-for="verdict in VERDICTS" :key="verdict" :value="verdict">{{ t(`verdict.${verdict}`) }}</option>
            </select>
          </div>
          <div class="field">
            <label for="tool-tested">{{ t('atools.testedAt') }}</label>
            <input id="tool-tested" v-model="draft.tested_at" class="input" type="date" :disabled="acting !== null" />
          </div>
          <div class="field">
            <label for="tool-verified">{{ t('atools.verifiedAt') }}</label>
            <div class="inline-action">
              <input id="tool-verified" v-model="draft.last_verified_at" class="input" type="date" :disabled="acting !== null" />
              <button
                class="btn btn-ghost btn-sm"
                type="button"
                :disabled="!editingId || acting !== null"
                @click="verifyToday"
              >
                {{ acting === 'verify' ? t('atools.verifying') : t('atools.verifyNow') }}
              </button>
            </div>
          </div>
        </section>

        <section class="form-section">
          <h3>{{ t('atools.sectionPublish') }}</h3>
          <div class="field">
            <label for="tool-status">{{ t('atools.status') }}</label>
            <select id="tool-status" v-model="draft.status" class="select" :disabled="acting !== null">
              <option v-for="status in STATUSES" :key="status" :value="status">{{ statusLabel(status) }}</option>
            </select>
          </div>
          <div class="field">
            <label for="tool-featured">{{ t('atools.featuredRank') }}</label>
            <input id="tool-featured" v-model="draft.featured_rank" class="input" type="number" step="1" :disabled="acting !== null" />
          </div>
          <div class="field">
            <label for="tool-sponsor">{{ t('atools.sponsor') }}</label>
            <input id="tool-sponsor" v-model="draft.sponsor_label" class="input" type="text" :disabled="acting !== null" />
          </div>
        </section>

        <section class="form-section">
          <h3>{{ t('atools.sectionSeo') }}</h3>
          <div class="field">
            <label for="tool-seo-title">{{ t('atools.seoTitle') }}</label>
            <input id="tool-seo-title" v-model="draft.seo_title" class="input" type="text" :disabled="acting !== null" />
          </div>
          <div class="field">
            <label for="tool-seo-description">{{ t('atools.seoDescription') }}</label>
            <textarea id="tool-seo-description" v-model="draft.seo_description" class="input" rows="3" :disabled="acting !== null"></textarea>
          </div>
        </section>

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
            @click="editingId && askArchive({ id: editingId, name: draft.name })"
          >
            {{ acting === 'archive' ? t('ach.archiving') : t('ach.archive') }}
          </button>
        </div>
      </div>
    </section>

    <ConfirmDialog
      :open="archiveTarget !== null"
      :title="t('atools.confirmArchiveTitle')"
      :body="`${t('atools.confirmArchiveBody')} ${archiveTarget?.name ?? ''}`"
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
  max-width: 260px;
}

.item-name {
  color: var(--fg);
  font-weight: 560;
}

.table {
  min-width: 1120px;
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

.form-section {
  display: grid;
  gap: 10px;
  padding: 14px 0;
  border-top: 1px solid var(--border);
}

.form-section:first-of-type {
  border-top: 0;
  padding-top: 4px;
}

.form-section h3 {
  font-size: 13px;
  font-weight: 600;
  color: var(--fg);
}

.field {
  display: grid;
  gap: 6px;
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
}

.feature-row {
  display: grid;
  grid-template-columns: minmax(0, 0.8fr) minmax(0, 1.2fr) auto;
  gap: 8px;
  align-items: center;
}

.add-row {
  justify-self: start;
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

.hint {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.6;
  margin-bottom: 4px;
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
  .feature-row {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
