<script setup lang="ts">
import type { TestingCategoryCount } from '@/types/api'
import { t } from '@/utils/i18n'

withDefaults(
  defineProps<{
    categories: TestingCategoryCount[]
    q: string
    category: string
    pricing: string
    deployment: string
    verdict: string
    sort: string
  }>(),
  { categories: () => [] },
)

const emit = defineEmits<{
  'update:q': [value: string]
  'update:category': [value: string]
  'update:pricing': [value: string]
  'update:deployment': [value: string]
  'update:verdict': [value: string]
  'update:sort': [value: string]
  reset: []
}>()

const PRICING = ['open_source', 'free', 'freemium', 'paid', 'enterprise'] as const
const DEPLOYMENTS = ['saas', 'self_hosted', 'hybrid'] as const
const VERDICTS = ['worth_trying', 'watch', 'avoid', 'reference'] as const
const SORTS = [
  { key: 'featured', label: 'testing.tools.sortFeatured' },
  { key: 'score', label: 'testing.tools.sortScore' },
  { key: 'updated', label: 'testing.tools.sortUpdated' },
  { key: 'name', label: 'testing.tools.sortName' },
] as const

function onInput(event: Event): void {
  emit('update:q', (event.target as HTMLInputElement).value)
}

function onSelect(event: Event): string {
  return (event.target as HTMLSelectElement).value
}
</script>

<template>
  <div class="tool-filters panel" role="search" :aria-label="t('testing.tools.filters')">
    <label class="filter-field filter-search">
      <span class="filter-label">{{ t('testing.tools.search') }}</span>
      <input
        class="input"
        type="search"
        :value="q"
        :placeholder="t('testing.tools.searchPlaceholder')"
        @input="onInput"
      />
    </label>

    <label class="filter-field">
      <span class="filter-label">{{ t('testing.tools.category') }}</span>
      <select class="select" :value="category" @change="emit('update:category', onSelect($event))">
        <option value="">{{ t('testing.tools.allCategories') }}</option>
        <option v-for="item in categories" :key="item.key" :value="item.key">
          {{ item.name }} ({{ item.count }})
        </option>
      </select>
    </label>

    <label class="filter-field">
      <span class="filter-label">{{ t('testing.tools.pricing') }}</span>
      <select class="select" :value="pricing" @change="emit('update:pricing', onSelect($event))">
        <option value="">{{ t('testing.tools.allPricing') }}</option>
        <option v-for="key in PRICING" :key="key" :value="key">{{ t(`pricing.${key}`) }}</option>
      </select>
    </label>

    <label class="filter-field">
      <span class="filter-label">{{ t('testing.tools.deployment') }}</span>
      <select class="select" :value="deployment" @change="emit('update:deployment', onSelect($event))">
        <option value="">{{ t('testing.tools.allDeployment') }}</option>
        <option v-for="key in DEPLOYMENTS" :key="key" :value="key">{{ t(`deploy.${key}`) }}</option>
      </select>
    </label>

    <label class="filter-field">
      <span class="filter-label">{{ t('testing.tools.verdict') }}</span>
      <select class="select" :value="verdict" @change="emit('update:verdict', onSelect($event))">
        <option value="">{{ t('testing.tools.allVerdict') }}</option>
        <option v-for="key in VERDICTS" :key="key" :value="key">{{ t(`verdict.${key}`) }}</option>
      </select>
    </label>

    <label class="filter-field">
      <span class="filter-label">{{ t('testing.tools.sort') }}</span>
      <select class="select" :value="sort" @change="emit('update:sort', onSelect($event))">
        <option v-for="item in SORTS" :key="item.key" :value="item.key">{{ t(item.label) }}</option>
      </select>
    </label>

    <button type="button" class="btn btn-ghost btn-sm filter-reset" @click="emit('reset')">
      {{ t('testing.tools.reset') }}
    </button>
  </div>
</template>

<style scoped>
.tool-filters {
  display: grid;
  grid-template-columns: minmax(200px, 2fr) repeat(4, minmax(120px, 1fr)) minmax(130px, 1fr) auto;
  gap: 10px;
  align-items: end;
  padding: 14px 16px;
  margin-bottom: var(--gap);
}

.filter-field {
  display: grid;
  gap: 5px;
  min-width: 0;
}

.filter-label {
  color: var(--muted);
  font-size: 11px;
}

.filter-field .input,
.filter-field .select {
  width: 100%;
}

.filter-reset {
  align-self: end;
  white-space: nowrap;
}

@media (max-width: 1180px) {
  .tool-filters {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .filter-search {
    grid-column: span 3;
  }
}

@media (max-width: 700px) {
  .tool-filters {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .filter-search {
    grid-column: span 2;
  }

  .filter-reset {
    grid-column: span 2;
  }
}
</style>
