<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { SearchResults } from '@/types/api'
import { categoryName } from '@/utils/format'
import { t } from '@/utils/i18n'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: [] }>()

const router = useRouter()
const term = ref('')
const loading = ref(false)
const error = ref<string | null>(null)
const results = ref<SearchResults | null>(null)
const active = ref(0)
const inputEl = ref<HTMLInputElement | null>(null)
let timer: ReturnType<typeof setTimeout> | undefined

watch(
  () => props.open,
  async (open) => {
    if (open) {
      term.value = ''
      results.value = null
      error.value = null
      active.value = 0
      await nextTick()
      inputEl.value?.focus()
    }
  },
)

watch(term, (value) => {
  clearTimeout(timer)
  if (value.trim().length < 2) {
    results.value = null
    return
  }
  timer = setTimeout(async () => {
    loading.value = true
    error.value = null
    try {
      const res = await api.search(value.trim())
      results.value = res.data
      active.value = 0
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : t('search.failed')
    } finally {
      loading.value = false
    }
  }, 220)
})

function close() {
  emit('close')
}

function go(path: string) {
  close()
  router.push(path)
}

function openFullSearch() {
  const q = term.value.trim()
  close()
  router.push({ name: 'search', query: q.length >= 2 ? { q } : {} })
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    close()
    return
  }
  const total = rows.value.length
  if (event.key === 'ArrowDown' && total) {
    event.preventDefault()
    active.value = (active.value + 1) % total
  }
  if (event.key === 'ArrowUp' && total) {
    event.preventDefault()
    active.value = (active.value - 1 + total) % total
  }
  if (event.key === 'Enter' && rows.value[active.value]) {
    event.preventDefault()
    go(rows.value[active.value].path)
  }
}

import { computed } from 'vue'

const rows = computed(() => {
  const list: { label: string; sub: string; kind: string; path: string }[] = []
  const r = results.value
  if (!r) return list
  for (const p of r.projects) list.push({ label: p.full_name, sub: p.one_liner_zh ?? '', kind: t('search.kindProject'), path: `/projects/${p.slug}` })
  for (const i of r.intelligence)
    list.push({ label: i.title, sub: categoryName(i.category), kind: t('search.kindIntel'), path: `/intelligence/${i.slug}` })
  for (const a of r.agents) list.push({ label: a.name, sub: a.one_liner_zh ?? '', kind: 'Agent', path: `/agents/${a.slug}` })
  for (const m of r.models) list.push({ label: m.display_name, sub: m.provider, kind: t('search.kindModel'), path: `/models/${m.slug}` })
  return list
})
</script>

<template>
  <div v-if="open" class="overlay" role="dialog" aria-modal="true" :aria-label="t('search.dialogLabel')" @click.self="close">
    <div class="dialog">
      <input
        ref="inputEl"
        v-model="term"
        class="dialog-input"
        type="search"
        :placeholder="t('search.placeholder')"
        @keydown="onKeydown"
      />
      <div class="dialog-results">
        <p v-if="loading" class="state" style="padding: 24px">{{ t('search.searching') }}</p>
        <p v-else-if="error" class="state error" style="padding: 24px">{{ error }}</p>
        <p v-else-if="term.trim().length < 2" class="state" style="padding: 24px">{{ t('search.hint') }}</p>
        <p v-else-if="!rows.length" class="state" style="padding: 24px"><strong>{{ t('search.noResults') }}</strong> {{ t('search.noResultsHint') }}</p>
        <button
          v-for="(row, index) in rows"
          v-else
          :key="row.path"
          type="button"
          class="dialog-row"
          :class="{ active: index === active }"
          @click="go(row.path)"
          @mouseenter="active = index"
        >
          <span>{{ row.label }}</span>
          <span style="color: var(--muted-dim); font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap">{{ row.sub }}</span>
          <span class="kind">{{ row.kind }}</span>
        </button>
        <button v-if="rows.length" type="button" class="dialog-row" style="border-top: 1px solid var(--border)" @click="openFullSearch">
          <span>{{ t('search.viewAll') }}</span>
          <span class="kind">Enter</span>
        </button>
      </div>
    </div>
  </div>
</template>
