<script setup lang="ts">
/**
 * Every intelligence item, published or not, with a one-click takedown.
 *
 * The review queue is for deciding what goes out; this page is for what is
 * already out. An operator needs to find a specific item — by title, by
 * category — and pull it, without walking a paginated queue of things they
 * already approved.
 */
import { computed, onMounted, ref } from 'vue'
import { adminApi, ApiError } from '@/api/client'
import type { ReviewQueueItem } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { categoryName, formatDate, relativeTime } from '@/utils/format'
import { t } from '@/utils/i18n'

const STATUS_TABS = [
  { value: 'published', labelKey: 'review.statusPublished' },
  { value: 'archived', labelKey: 'review.statusArchived' },
  { value: 'in_review', labelKey: 'review.statusPending' },
] as const

const loading = ref(true)
const error = ref<string | null>(null)
const rows = ref<ReviewQueueItem[]>([])
const status = ref<string>('published')
const page = ref(1)
const pageSize = 20
const total = ref(0)
const term = ref('')
const busy = ref<string | null>(null)
const notice = ref<string | null>(null)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const filtered = computed(() => {
  const q = term.value.trim().toLowerCase()
  if (!q) return rows.value
  return rows.value.filter(
    (row) => row.title.toLowerCase().includes(q) || row.slug.toLowerCase().includes(q),
  )
})

async function load() {
  loading.value = true
  error.value = null
  notice.value = null
  try {
    const res = await adminApi.queue({ status: status.value, page: page.value, page_size: pageSize })
    rows.value = res.data
    total.value = res.meta?.total ?? res.data.length
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('review.loadFailed')
  } finally {
    loading.value = false
  }
}

function setStatus(next: string) {
  status.value = next
  page.value = 1
  load()
}

function changePage(next: number) {
  page.value = next
  load()
}

async function takedown(row: ReviewQueueItem) {
  if (busy.value) return
  const action = row.status === 'archived' ? 'restore' : 'archive'
  const prompt = action === 'archive' ? t('review.confirmArchive') : t('review.confirmRestore')
  if (!window.confirm(`${prompt}\n\n${row.title}`)) return
  busy.value = row.id
  error.value = null
  try {
    if (action === 'archive') await adminApi.archive(row.id, t('review.takedownReason'))
    else await adminApi.approve(row.id, t('review.restoreReason'))
    notice.value = action === 'archive' ? t('review.archived') : t('review.restored')
    await load()
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('review.actionFailed')
  } finally {
    busy.value = null
  }
}

onMounted(load)
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1 class="page-title">{{ t('admin.itemsTitle') }}</h1>
        <p class="page-sub">{{ t('admin.itemsSubtitle') }}</p>
      </div>
      <div class="tabs">
        <button
          v-for="tab in STATUS_TABS"
          :key="tab.value"
          class="tab"
          :class="{ active: status === tab.value }"
          @click="setStatus(tab.value)"
        >
          {{ t(tab.labelKey) }}
        </button>
      </div>
    </div>

    <div class="toolbar">
      <input
        v-model="term"
        class="input"
        type="search"
        :placeholder="t('admin.itemsSearch')"
        style="max-width: 320px"
      />
      <span class="muted">{{ total }} {{ t('common.items') }}</span>
    </div>

    <p v-if="notice" class="notice" role="status">{{ notice }}</p>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <section v-else class="panel">
      <div class="panel-body" style="padding: 0">
        <table class="data-table">
          <thead>
            <tr>
              <th>{{ t('review.colTitle') }}</th>
              <th style="width: 110px">{{ t('review.colCategory') }}</th>
              <th style="width: 100px">{{ t('review.colStatus') }}</th>
              <th style="width: 110px">{{ t('review.colTime') }}</th>
              <th style="width: 120px"></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in filtered" :key="row.id">
              <td class="title-cell">
                <span class="item-title">{{ row.title }}</span>
                <span class="item-slug">{{ row.slug }}</span>
              </td>
              <td>{{ categoryName(row.category) }}</td>
              <td>
                <span class="chip" :class="row.status === 'published' ? 'accent' : 'warning'">
                  {{ row.status === 'published' ? t('review.statusPublished') : row.status === 'archived' ? t('review.statusArchived') : t('review.statusPending') }}
                </span>
              </td>
              <td :title="formatDate(row.created_at, true)">{{ relativeTime(row.created_at) }}</td>
              <td style="text-align: right">
                <button
                  class="btn btn-sm"
                  :class="row.status === 'archived' ? 'btn-ghost' : 'btn-danger'"
                  :disabled="busy !== null"
                  @click="takedown(row)"
                >
                  {{ busy === row.id ? '…' : row.status === 'archived' ? t('review.actionRestore') : t('review.actionTakedown') }}
                </button>
              </td>
            </tr>
            <tr v-if="!filtered.length">
              <td colspan="5" class="state" style="padding: 32px">{{ t('review.emptyQueue') }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <div v-if="totalPages > 1" class="pager">
      <button class="btn btn-ghost btn-sm" :disabled="page <= 1" @click="changePage(page - 1)">
        {{ t('common.prev') }}
      </button>
      <span class="muted">{{ page }} / {{ totalPages }}</span>
      <button class="btn btn-ghost btn-sm" :disabled="page >= totalPages" @click="changePage(page + 1)">
        {{ t('common.next') }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 12px;
}

.notice {
  margin-bottom: 12px;
  padding: 9px 14px;
  border: 1px solid var(--accent);
  border-radius: var(--radius);
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 12.5px;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
}

.data-table th,
.data-table td {
  padding: 10px 16px;
  border-bottom: 1px solid var(--border);
  text-align: left;
  vertical-align: middle;
}

.data-table th {
  font-weight: 550;
  color: var(--muted);
  font-size: 11.5px;
}

.data-table tbody tr:last-child td {
  border-bottom: none;
}

.title-cell {
  display: grid;
  gap: 2px;
  max-width: 560px;
}

.item-title {
  color: var(--fg);
  line-height: 1.45;
}

.item-slug {
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--muted-dim);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.muted {
  color: var(--muted-dim);
  font-size: 12px;
}

.pager {
  display: flex;
  align-items: center;
  gap: 12px;
  justify-content: center;
  margin-top: var(--gap);
}
</style>
