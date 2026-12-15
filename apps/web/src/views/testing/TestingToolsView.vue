<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { TestingCategoryCount, ToolCardData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import ToolCard from '@/components/testing/ToolCard.vue'
import ToolFilters from '@/components/testing/ToolFilters.vue'
import { t } from '@/utils/i18n'
import { usePageMeta, type PageMeta } from '@/utils/seo'

const route = useRoute()
const router = useRouter()

const PAGE_SIZE = 20

const loading = ref(true)
const error = ref<string | null>(null)
const tools = ref<ToolCardData[]>([])
const categories = ref<TestingCategoryCount[]>([])
const total = ref(0)
const meta = ref<PageMeta | null>(null)

const searchTerm = ref(String(route.query.q ?? ''))

const category = computed(() => String(route.query.category ?? ''))
const pricing = computed(() => String(route.query.pricing ?? ''))
const deployment = computed(() => String(route.query.deployment ?? ''))
const verdict = computed(() => String(route.query.verdict ?? ''))
const sort = computed(() => String(route.query.sort ?? 'featured'))
const page = computed(() => Math.max(1, Number(route.query.page ?? 1) || 1))

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / PAGE_SIZE)))
const filtered = computed(
  () => Boolean(route.query.q || route.query.pricing || route.query.deployment || route.query.verdict || route.query.sort || route.query.page),
)

usePageMeta(meta)

function updateQuery(patch: Record<string, string | null>): void {
  const next = { ...route.query }
  for (const [key, value] of Object.entries(patch)) {
    if (value === null || value === '') delete next[key]
    else next[key] = value
  }
  void router.replace({ query: next })
}

function resetFilters(): void {
  searchTerm.value = ''
  if (Object.keys(route.query).length) void router.replace({ query: {} })
  else void load()
}

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    const res = await api.testingTools({
      q: route.query.q ? String(route.query.q) : undefined,
      category: category.value || undefined,
      pricing: pricing.value || undefined,
      deployment: deployment.value || undefined,
      verdict: verdict.value || undefined,
      sort: sort.value,
      page: page.value,
      page_size: PAGE_SIZE,
    })
    tools.value = res.data
    total.value = res.meta.total ?? res.data.length
    meta.value = {
      title: t('testing.tools.title'),
      description: t('testing.tools.sub'),
      robots: filtered.value ? 'noindex,follow' : undefined,
    }
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('testing.loadFailed')
  } finally {
    loading.value = false
  }
}

let debounce: ReturnType<typeof setTimeout> | undefined
watch(searchTerm, (value) => {
  clearTimeout(debounce)
  debounce = setTimeout(() => {
    if (value.trim() === String(route.query.q ?? '')) return
    updateQuery({ q: value.trim() || null, page: null })
  }, 320)
})

watch(
  () => [route.query.q, route.query.category, route.query.pricing, route.query.deployment, route.query.verdict, route.query.sort, route.query.page],
  () => {
    if (String(route.query.q ?? '') !== searchTerm.value) {
      searchTerm.value = String(route.query.q ?? '')
    }
    void load()
  },
  { immediate: true },
)

onMounted(async () => {
  try {
    const res = await api.testingCategories()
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
        <h1 class="page-title">{{ t('testing.tools.title') }}</h1>
        <p class="page-sub">{{ t('testing.tools.sub') }}</p>
      </div>
      <span v-if="!loading && !error" class="chip">{{ t('testing.tools.count').replace('{n}', String(total)) }}</span>
    </header>

    <ToolFilters
      :categories="categories"
      :q="searchTerm"
      :category="category"
      :pricing="pricing"
      :deployment="deployment"
      :verdict="verdict"
      :sort="sort"
      @update:q="searchTerm = $event"
      @update:category="updateQuery({ category: $event || null, page: null })"
      @update:pricing="updateQuery({ pricing: $event || null, page: null })"
      @update:deployment="updateQuery({ deployment: $event || null, page: null })"
      @update:verdict="updateQuery({ verdict: $event || null, page: null })"
      @update:sort="updateQuery({ sort: $event === 'featured' ? null : $event, page: null })"
      @reset="resetFilters"
    />

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState
      v-else-if="!tools.length"
      state="empty"
      :title="t('testing.tools.emptyTitle')"
      :message="t('testing.tools.emptyBody')"
    />

    <template v-else>
      <div class="grid grid-12">
        <div v-for="tool in tools" :key="tool.slug" class="col-4">
          <ToolCard :tool="tool" />
        </div>
      </div>

      <nav v-if="totalPages > 1" class="pager" :aria-label="t('testing.tools.page').replace('{page}', String(page)).replace('{total}', String(totalPages))">
        <button
          type="button"
          class="btn btn-ghost btn-sm"
          :disabled="page <= 1"
          @click="updateQuery({ page: page > 2 ? String(page - 1) : null })"
        >
          {{ t('testing.tools.prev') }}
        </button>
        <span class="pager-label">
          {{ t('testing.tools.page').replace('{page}', String(page)).replace('{total}', String(totalPages)) }}
        </span>
        <button
          type="button"
          class="btn btn-ghost btn-sm"
          :disabled="page >= totalPages"
          @click="updateQuery({ page: String(page + 1) })"
        >
          {{ t('testing.tools.next') }}
        </button>
      </nav>
    </template>
  </div>
</template>

<style scoped>
.pager {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  margin-top: 22px;
}

.pager-label {
  color: var(--muted);
  font-size: 12px;
}
</style>
