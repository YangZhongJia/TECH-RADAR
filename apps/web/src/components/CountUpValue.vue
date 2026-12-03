<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useCountUp } from '@/composables/useCountUp'
import { formatCompact, formatNumber } from '@/utils/format'

// One instance per rendered figure: the composable observes its own element and
// keeps a private "done" flag, so a v-for list gets independent counters that
// never rewind.
const props = withDefaults(
  defineProps<{ target: number; format?: 'number' | 'compact' }>(),
  { format: 'number' },
)

const { el, value } = useCountUp(() => props.target)

// A visibility refresh can replace the figure after the count has settled;
// follow the new API value instead of freezing on the number first seen. A
// zero target never animates, so it starts out settled.
const settled = ref(props.target <= 0)
watch(value, (current) => {
  if (current === props.target) settled.value = true
})
watch(
  () => props.target,
  (next) => {
    if (settled.value) value.value = next
  },
)

const text = computed(() => (props.format === 'compact' ? formatCompact(value.value) : formatNumber(value.value)))
</script>

<template>
  <span ref="el" class="count-up">{{ text }}</span>
</template>
