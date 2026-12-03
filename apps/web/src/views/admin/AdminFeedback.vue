<script setup lang="ts">
/**
 * Messages left through the footer form.
 *
 * Read-only on purpose: the value is in reading them, and a reply happens by
 * the contact the reader chose to leave, not through this console. Status
 * filters exist so an operator can work the new ones without scrolling past
 * everything already handled.
 */
import { computed, onMounted, ref } from 'vue'
import { adminApi, ApiError } from '@/api/client'
import type { FeedbackRowData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatDate, relativeTime } from '@/utils/format'
import { t } from '@/utils/i18n'

const loading = ref(true)
const error = ref<string | null>(null)
const rows = ref<FeedbackRowData[]>([])
const status = ref<'pending' | 'all'>('pending')

const CATEGORY_LABELS: Record<string, string> = {
  correction: 'feedback.catCorrection',
  suggestion: 'feedback.catSuggestion',
  bug: 'feedback.catBug',
  other: 'feedback.catOther',
}

const counts = computed(() => {
  const out: Record<string, number> = {}
  for (const row of rows.value) out[row.category] = (out[row.category] ?? 0) + 1
  return out
})

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await adminApi.feedback(status.value)
    rows.value = res.data
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('analytics.loadFailed')
  } finally {
    loading.value = false
  }
}

function setStatus(next: 'pending' | 'all') {
  status.value = next
  load()
}

onMounted(load)
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1 class="page-title">{{ t('admin.feedbackTitle') }}</h1>
        <p class="page-sub">{{ t('admin.feedbackSubtitle') }}</p>
      </div>
      <div class="tabs">
        <button
          class="tab"
          :class="{ active: status === 'pending' }"
          @click="setStatus('pending')"
        >
          {{ t('admin.feedbackAll') === 'All' ? 'Pending' : '待处理' }}
        </button>
        <button class="tab" :class="{ active: status === 'all' }" @click="setStatus('all')">
          {{ t('admin.feedbackAll') }}
        </button>
      </div>
    </div>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <section v-else class="panel">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('admin.feedbackTitle') }}</h2>
        <span class="panel-more">{{ rows.length }} {{ t('common.items') }}</span>
      </div>
      <div class="panel-body" style="padding: 0">
        <table class="data-table">
          <thead>
            <tr>
              <th style="width: 110px">{{ t('admin.feedbackColCategory') }}</th>
              <th>{{ t('admin.feedbackColMessage') }}</th>
              <th style="width: 190px">{{ t('admin.feedbackColPage') }}</th>
              <th style="width: 170px">{{ t('admin.feedbackColContact') }}</th>
              <th style="width: 120px">{{ t('admin.feedbackColTime') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.id">
              <td>
                <span class="chip" :class="row.category === 'bug' ? 'warning' : 'accent'">
                  {{ t(CATEGORY_LABELS[row.category] ?? 'feedback.catOther') }}
                </span>
              </td>
              <td class="message-cell">{{ row.message }}</td>
              <td>
                <code v-if="row.page_path" class="path">{{ row.page_path }}</code>
                <span v-else class="muted">—</span>
              </td>
              <td>
                <span v-if="row.contact" class="contact">{{ row.contact }}</span>
                <span v-else class="muted">—</span>
              </td>
              <td :title="formatDate(row.created_at, true)">{{ relativeTime(row.created_at) }}</td>
            </tr>
            <tr v-if="!rows.length">
              <td colspan="5" class="state" style="padding: 32px">{{ t('admin.feedbackEmpty') }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <p v-if="rows.length" class="page-note">
      <span v-for="(count, key) in counts" :key="key" class="note-item">
        {{ t(CATEGORY_LABELS[key] ?? 'feedback.catOther') }} {{ count }}
      </span>
    </p>
  </div>
</template>

<style scoped>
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
  vertical-align: top;
}

.data-table th {
  font-weight: 550;
  color: var(--muted);
  font-size: 11.5px;
}

.data-table tbody tr:last-child td {
  border-bottom: none;
}

.message-cell {
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.55;
  max-width: 520px;
}

.path,
.contact {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--muted);
  word-break: break-all;
}

.muted {
  color: var(--muted-dim);
}

.page-note {
  display: flex;
  gap: 14px;
  margin-top: 12px;
  font-size: 12px;
  color: var(--muted-dim);
}
</style>
