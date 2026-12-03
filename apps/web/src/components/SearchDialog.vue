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
      <div class="dialog-field" :class="{ 'is-filled': term.trim().length > 0 }">
        <span class="dialog-ripple" aria-hidden="true"></span>
        <input
          ref="inputEl"
          v-model="term"
          class="dialog-input"
          type="search"
          :placeholder="t('search.placeholder')"
          @keydown="onKeydown"
        />
        <span class="dialog-underline" aria-hidden="true"></span>
      </div>
      <div class="dialog-results">
        <p v-if="loading" class="state" style="padding: 24px">{{ t('search.searching') }}</p>
        <p v-else-if="error" class="state error" style="padding: 24px">{{ error }}</p>
        <p v-else-if="term.trim().length < 2" class="state" style="padding: 24px">{{ t('search.hint') }}</p>
        <div v-else-if="!rows.length" class="empty">
          <span class="empty-radar" aria-hidden="true">
            <i class="empty-sweep"></i>
            <i class="empty-blip empty-blip--one"></i>
            <i class="empty-blip empty-blip--two"></i>
          </span>
          <p class="empty-title">{{ t('search.noResults') }}</p>
          <p class="empty-hint">{{ t('search.noResultsHint') }}</p>
        </div>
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

<style scoped>
/* The field owns the focus affordance: a hairline that grows from the centre
   instead of a box, so the dialog keeps its flat, single-rule look. */
.dialog-field {
  position: relative;
}

.dialog-input {
  position: relative;
  z-index: 1;
}

.dialog-underline {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 2;
  height: 2px;
  background: linear-gradient(90deg, transparent, var(--accent) 18%, var(--accent) 82%, transparent);
  transform: scaleX(0);
  transform-origin: center;
  transition: transform 0.28s ease-out;
  pointer-events: none;
}

.dialog-field:focus-within .dialog-underline {
  transform: scaleX(1);
}

/* A 6%-opacity radial breath behind the text: present enough to feel alive,
   faint enough that it never competes with the results. */
.dialog-ripple {
  position: absolute;
  inset: -6px -4px;
  z-index: 0;
  background: radial-gradient(70% 120% at 50% 50%, color-mix(in srgb, var(--accent) 60%, transparent), transparent 72%);
  opacity: 0;
  transition: opacity 0.6s ease;
  pointer-events: none;
}

.dialog-field.is-filled .dialog-ripple {
  animation: search-ripple 7s ease-in-out infinite;
}

@keyframes search-ripple {
  0%,
  100% {
    opacity: 0.03;
    transform: scale(0.94);
  }
  50% {
    opacity: 0.06;
    transform: scale(1.04);
  }
}

/* Empty results: a still radar with a slow sweep. No canvas, no library — a
   conic gradient is the sweep and the blips are three-pixel dots. */
.empty {
  display: grid;
  justify-items: center;
  gap: 5px;
  padding: 30px 24px 34px;
  text-align: center;
}

.empty-radar {
  position: relative;
  width: 88px;
  height: 88px;
  margin-bottom: 8px;
  border-radius: 50%;
  border: 1px solid var(--border);
  overflow: hidden;
  background:
    radial-gradient(circle at 50% 50%, transparent 30%, var(--rule) 31%, transparent 32%),
    radial-gradient(circle at 50% 50%, transparent 62%, var(--rule) 63%, transparent 64%);
}

.empty-sweep {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background: conic-gradient(
    from 0deg,
    transparent 0deg 300deg,
    color-mix(in srgb, var(--accent) 16%, transparent) 352deg,
    color-mix(in srgb, var(--accent) 42%, transparent) 360deg
  );
  animation: radar-sweep 4.8s linear infinite;
}

.empty-blip {
  position: absolute;
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--accent);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 16%, transparent);
  opacity: 0.7;
}

.empty-blip--one {
  top: 27%;
  left: 61%;
}

.empty-blip--two {
  top: 61%;
  left: 31%;
  width: 3px;
  height: 3px;
}

@keyframes radar-sweep {
  to {
    transform: rotate(360deg);
  }
}

.empty-title {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--fg);
}

.empty-hint {
  margin: 0;
  font-size: 12px;
  color: var(--muted-dim);
}

@media (prefers-reduced-motion: reduce) {
  .dialog-underline,
  .dialog-ripple {
    transition: none;
  }
  /* The quiet bits of motion are the first to go; the state stays legible. */
  .dialog-field.is-filled .dialog-ripple,
  .empty-sweep {
    display: none;
  }
}
</style>
