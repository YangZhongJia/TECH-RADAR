<script setup lang="ts">
import { computed } from 'vue'
import { t } from '@/utils/i18n'

/**
 * Verdict is the one editorial judgement on every card. It is rendered as a
 * word first and a tint second: colour alone fails for colour-blind readers and
 * in prerendered text-only output.
 */
const props = withDefaults(
  defineProps<{ verdict: string | null | undefined; size?: 'sm' | 'md' }>(),
  { verdict: null, size: 'md' },
)

const TONES: Record<string, string> = {
  worth_trying: 'success',
  watch: 'warning',
  avoid: 'danger',
  reference: 'accent',
}

const tone = computed(() => TONES[props.verdict ?? ''] ?? '')
const label = computed(() => {
  const key = `verdict.${props.verdict ?? 'unknown'}`
  const text = t(key)
  return text === key ? t('verdict.unknown') : text
})
</script>

<template>
  <span class="chip verdict-badge" :class="[tone, size === 'sm' ? 'verdict-sm' : '']">{{ label }}</span>
</template>

<style scoped>
.verdict-badge {
  font-weight: 600;
  letter-spacing: 0.01em;
}

.verdict-sm {
  font-size: 10.5px;
  padding: 1px 7px;
}
</style>
