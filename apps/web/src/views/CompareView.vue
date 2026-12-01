<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { ProjectCardData, ProjectDetailData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { categoryName, formatCompact, formatDate, formatDelta, formatNumber } from '@/utils/format'
import { topicName } from '@/utils/topics'
import { t } from '@/utils/i18n'

const MAX_SELECTED = 4

const route = useRoute()
const router = useRouter()

const pickerLoading = ref(true)
const pickerError = ref<string | null>(null)
const pickerProjects = ref<ProjectCardData[]>([])
const pickerQuery = ref('')

const compareLoading = ref(false)
const compareError = ref<string | null>(null)
const compared = ref<ProjectCardData[]>([])
const details = ref<Record<string, ProjectDetailData>>({})
let compareSeq = 0

function parseRepos(value: unknown): string[] {
  const raw = Array.isArray(value) ? value.join(',') : typeof value === 'string' ? value : ''
  const seen = new Set<string>()
  const slugs: string[] = []
  for (const part of raw.split(',')) {
    const slug = part.trim()
    if (!slug || seen.has(slug)) continue
    seen.add(slug)
    slugs.push(slug)
    if (slugs.length >= MAX_SELECTED) break
  }
  return slugs
}

const selected = computed(() => parseRepos(route.query.repos))
const isFull = computed(() => selected.value.length >= MAX_SELECTED)

const pickerMap = computed(() => new Map(pickerProjects.value.map((project) => [project.slug, project])))

const filteredPicker = computed(() => {
  const term = pickerQuery.value.trim().toLowerCase()
  if (!term) return pickerProjects.value
  return pickerProjects.value.filter((project) => {
    const haystack = [
      project.name,
      project.owner,
      project.full_name,
      project.one_liner_zh ?? '',
      ...project.site_topics.map((key) => topicName(key)),
    ]
    return haystack.some((value) => value.toLowerCase().includes(term))
  })
})

function labelFor(slug: string): string {
  const inPicker = pickerMap.value.get(slug)
  if (inPicker) return inPicker.name
  const inCompare = compared.value.find((project) => project.slug === slug)
  return inCompare?.name ?? slug
}

const visiblePicker = computed(() => {
  const selectedSet = new Set(selected.value)
  const chosen = filteredPicker.value.filter((project) => selectedSet.has(project.slug))
  const rest = filteredPicker.value.filter((project) => !selectedSet.has(project.slug))
  return [...chosen, ...rest].slice(0, pickerQuery.value.trim() ? 60 : 32)
})

function canAdd(slug: string): boolean {
  return !isFull.value || selected.value.includes(slug)
}

function commit(next: string[]) {
  const query = { ...route.query }
  if (next.length) query.repos = next.join(',')
  else delete query.repos
  void router.replace({ query })
}

function select(slug: string) {
  const current = selected.value
  if (current.includes(slug)) commit(current.filter((item) => item !== slug))
  else if (current.length < MAX_SELECTED) commit([...current, slug])
}

function remove(slug: string) {
  commit(selected.value.filter((item) => item !== slug))
}

function openIssues(project: ProjectCardData): string {
  const detail = details.value[project.slug]
  return detail ? formatNumber(detail.open_issues) : '—'
}

function firstSeen(project: ProjectCardData): string {
  const detail = details.value[project.slug]
  return detail ? formatDate(detail.first_seen_at) : '—'
}

function deltaStyle(value: number): Record<string, string> | undefined {
  if (value > 0) return { color: 'var(--success)' }
  if (value < 0) return { color: 'var(--error)' }
  return undefined
}

async function loadPicker() {
  pickerLoading.value = true
  pickerError.value = null
  try {
    const res = await api.projects({ page_size: 100, sort: 'stars' })
    pickerProjects.value = res.data
  } catch (err) {
    pickerError.value = err instanceof ApiError ? err.message : t('projects.loadFailed')
  } finally {
    pickerLoading.value = false
  }
}

async function loadCompare() {
  const slugs = selected.value
  const token = ++compareSeq
  details.value = {}
  compareError.value = null

  if (slugs.length < 2) {
    compared.value = []
    compareLoading.value = false
    return
  }

  compareLoading.value = true
  try {
    const res = await api.compare(slugs.join(','))
    if (token !== compareSeq) return
    const bySlug = new Map(res.data.map((project) => [project.slug, project]))
    compared.value = slugs
      .map((slug) => bySlug.get(slug))
      .filter((project): project is ProjectCardData => project !== undefined)

    const settled = await Promise.allSettled(slugs.map((slug) => api.project(slug)))
    if (token !== compareSeq) return
    const enriched: Record<string, ProjectDetailData> = {}
    settled.forEach((result, index) => {
      if (result.status === 'fulfilled') enriched[slugs[index]] = result.value.data
    })
    details.value = enriched
  } catch (err) {
    if (token !== compareSeq) return
    compared.value = []
    compareError.value = err instanceof ApiError ? err.message : t('compare.loadCompareFailed')
  } finally {
    if (token === compareSeq) compareLoading.value = false
  }
}

watch(() => selected.value.join(','), () => void loadCompare(), { immediate: true })
onMounted(loadPicker)
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('compare.title') }}</h1>
        <p class="page-sub">{{ t('compare.subtitle') }}</p>
      </div>
      <RouterLink class="btn btn-ghost btn-sm" to="/projects" style="flex-shrink: 0; white-space: nowrap">
        {{ t('compare.backToProjects') }}
      </RouterLink>
    </header>

    <section class="panel">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('compare.selectProjects') }}</h2>
        <span class="panel-more">{{ selected.length }} / {{ MAX_SELECTED }} {{ t('compare.selected') }}</span>
      </div>
      <div class="panel-body">
        <div style="display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-bottom: 12px">
          <input
            v-model="pickerQuery"
            class="input"
            type="search"
            :placeholder="t('compare.searchPlaceholder')"
            style="flex: 1; min-width: 200px"
          />
          <span style="color: var(--muted); font-size: 12.5px">
            {{ isFull ? t('compare.fullHint') : t('compare.pickHint') }}
          </span>
        </div>

        <div v-if="selected.length" style="display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px">
          <button
            v-for="slug in selected"
            :key="slug"
            type="button"
            class="chip accent"
            style="cursor: pointer"
            :title="`${t('compare.remove')} ${labelFor(slug)}`"
            @click="remove(slug)"
          >
            {{ labelFor(slug) }} ×
          </button>
        </div>

        <DataState v-if="pickerLoading" state="loading" />
        <DataState v-else-if="pickerError" state="error" :message="pickerError" />
        <DataState
          v-else-if="!filteredPicker.length"
          state="empty"
          :title="t('compare.emptyPickerTitle')"
          :message="t('compare.emptyPickerMessage')"
        />
        <div v-else style="display: flex; flex-wrap: wrap; gap: 8px; max-height: 220px; overflow-y: auto">
          <button
            v-for="project in visiblePicker"
            :key="project.slug"
            type="button"
            class="chip"
            :class="{ accent: selected.includes(project.slug) }"
            :style="{
              cursor: canAdd(project.slug) ? 'pointer' : 'not-allowed',
              opacity: canAdd(project.slug) ? 1 : 0.45,
            }"
            :disabled="!canAdd(project.slug)"
            :aria-pressed="selected.includes(project.slug)"
            @click="select(project.slug)"
          >
            {{ project.name }}
            <span style="color: var(--muted-dim)">★ {{ formatCompact(project.stars) }}</span>
          </button>
        </div>

        <p class="chart-note" style="padding: 10px 0 0">
          {{ t('compare.pickerNotePre') }} {{ visiblePicker.length }}{{ t('compare.pickerNotePost') }}
        </p>
      </div>
    </section>

    <section class="panel" style="margin-top: var(--gap)">
      <div class="panel-head">
        <h2 class="panel-title">{{ t('compare.tableTitle') }}</h2>
        <span class="panel-more">{{ t('compare.tableNote') }}</span>
      </div>
      <div class="panel-body">
        <template v-if="selected.length < 2">
          <DataState
            state="empty"
            :title="t('compare.needTwoTitle')"
            :message="t('compare.needTwoMessage')"
          />
          <div style="text-align: center; padding-bottom: 14px">
            <RouterLink class="btn btn-ghost btn-sm" to="/projects">{{ t('compare.goPick') }}</RouterLink>
          </div>
        </template>
        <DataState v-else-if="compareLoading" state="loading" />
        <DataState v-else-if="compareError" state="error" :message="compareError" />
        <DataState
          v-else-if="compared.length < 2"
          state="empty"
          :title="t('compare.insufficientTitle')"
          :message="t('compare.insufficientMessage')"
        />
        <div v-else class="table-wrap">
          <table
            class="table"
            :style="{ minWidth: `${Math.max(640, 180 + compared.length * 220)}px`, tableLayout: 'fixed', overflowWrap: 'anywhere' }"
          >
            <colgroup>
              <col style="width: 18%" />
              <col v-for="project in compared" :key="project.slug" />
            </colgroup>
            <thead>
              <tr>
                <th scope="col" style="min-width: 96px">{{ t('compare.colItem') }}</th>
                <th v-for="project in compared" :key="project.slug" scope="col" style="min-width: 168px">
                  <RouterLink :to="`/projects/${project.slug}`" class="inline-link" style="font-size: 13.5px">
                    {{ project.name }}
                  </RouterLink>
                  <div style="color: var(--muted-dim); font-size: 11px; font-weight: 400">{{ project.owner }}</div>
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">{{ t('compare.rowSummary') }}</th>
                <td v-for="project in compared" :key="project.slug">
                  {{ project.one_liner_zh || project.description_zh || t('card.noSummary') }}
                </td>
              </tr>
              <tr>
                <th scope="row">{{ t('compare.rowCategory') }}</th>
                <td v-for="project in compared" :key="project.slug">{{ categoryName(project.category_key) }}</td>
              </tr>
              <tr>
                <th scope="row">{{ t('compare.rowTopics') }}</th>
                <td v-for="project in compared" :key="project.slug">
                  <template v-if="project.site_topics.length">
                    <span
                      v-for="key in project.site_topics"
                      :key="key"
                      class="chip"
                      style="margin: 2px 4px 2px 0"
                    >
                      {{ topicName(key) }}
                    </span>
                  </template>
                  <template v-else>—</template>
                </td>
              </tr>
              <tr>
                <th scope="row">{{ t('compare.rowLanguage') }}</th>
                <td v-for="project in compared" :key="project.slug">{{ project.primary_language || '—' }}</td>
              </tr>
              <tr>
                <th scope="row">{{ t('compare.rowLicense') }}</th>
                <td v-for="project in compared" :key="project.slug">{{ project.license_spdx || '—' }}</td>
              </tr>
              <tr>
                <th scope="row">Star</th>
                <td v-for="project in compared" :key="project.slug" class="num">{{ formatNumber(project.stars) }}</td>
              </tr>
              <tr>
                <th scope="row">Fork</th>
                <td v-for="project in compared" :key="project.slug" class="num">{{ formatNumber(project.forks) }}</td>
              </tr>
              <tr>
                <th scope="row">Open Issues</th>
                <td v-for="project in compared" :key="project.slug" class="num">{{ openIssues(project) }}</td>
              </tr>
              <tr>
                <th scope="row">{{ t('compare.rowGrowth24') }}</th>
                <td
                  v-for="project in compared"
                  :key="project.slug"
                  class="num"
                  :style="deltaStyle(project.stars_delta_24h)"
                >
                  {{ formatDelta(project.stars_delta_24h) }}
                </td>
              </tr>
              <tr>
                <th scope="row">{{ t('compare.rowGrowth7') }}</th>
                <td
                  v-for="project in compared"
                  :key="project.slug"
                  class="num"
                  :style="deltaStyle(project.stars_delta_7d)"
                >
                  {{ formatDelta(project.stars_delta_7d) }}
                </td>
              </tr>
              <tr>
                <th scope="row">{{ t('compare.rowGrowth30') }}</th>
                <td
                  v-for="project in compared"
                  :key="project.slug"
                  class="num"
                  :style="deltaStyle(project.stars_delta_30d)"
                >
                  {{ formatDelta(project.stars_delta_30d) }}
                </td>
              </tr>
              <tr>
                <th scope="row">{{ t('compare.rowPushed') }}</th>
                <td v-for="project in compared" :key="project.slug">{{ formatDate(project.pushed_at) }}</td>
              </tr>
              <tr>
                <th scope="row">{{ t('compare.rowFirstSeen') }}</th>
                <td v-for="project in compared" :key="project.slug">{{ firstSeen(project) }}</td>
              </tr>
              <tr>
                <th scope="row">{{ t('compare.rowLinks') }}</th>
                <td v-for="project in compared" :key="project.slug">
                  <a
                    :href="project.repository_url"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="inline-link"
                  >
                    {{ t('compare.linkRepo') }}
                  </a>
                  <template v-if="project.homepage_url">
                    <span style="color: var(--muted-dim)"> · </span>
                    <a :href="project.homepage_url" target="_blank" rel="noopener noreferrer" class="inline-link">{{ t('compare.linkHomepage') }}</a>
                  </template>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <p class="chart-note" style="padding: 14px 0 0">
      {{ t('compare.footer') }}
    </p>
  </div>
</template>
