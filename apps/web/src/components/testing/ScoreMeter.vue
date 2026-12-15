<script setup lang="ts">
import { computed } from 'vue'
import { t } from '@/utils/i18n'

const props = withDefaults(defineProps<{ score: number | null | undefined; label?: string }>(), {
  score: null,
  label: '',
})

const bounded = computed(() => {
  const value = props.score
  if (value === null || value === undefined || Number.isNaN(value)) return null
  return Math.min(100, Math.max(0, value))
})

const text = computed(() => (bounded.value === null ? '—' : String(Math.round(bounded.value))))
const width = computed(() => `${bounded.value ?? 0}%`)
</script>

<template>
  <div class="score-meter" role="img" :aria-label="`${label || t('testing.score')}: ${text}/100`">
    <div class="score-meter-row">
      <strong class="score-meter-value">{{ text }}</strong>
      <span class="score-meter-max">/100</span>
    </div>
    <div class="score-meter-track" aria-hidden="true">
      <span class="score-meter-fill" :style="{ width }"></span>
    </div>
  </div>
</template>

<style scoped>
.score-meter {
  display: grid;
  gap: 4px;
  min-width: 84px;
}

.score-meter-row {
  display: flex;
  align-items: baseline;
  gap: 2px;
}

.score-meter-value {
  font-family: var(--font-mono);
  font-size: 15px;
  font-weight: 650;
  color: var(--fg);
}

.score-meter-max {
  font-size: 10.5px;
  color: var(--muted-dim);
}

.score-meter-track {
  height: 3px;
  border-radius: 999px;
  background: var(--surface-3);
  overflow: hidden;
}

.score-meter-fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--accent);
}
</style>
