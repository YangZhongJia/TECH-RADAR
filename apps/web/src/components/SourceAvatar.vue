<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { initials } from '@/utils/format'
import { t } from '@/utils/i18n'

const props = withDefaults(
  defineProps<{ src?: string | null; name: string; size?: number; label?: string }>(),
  { src: null, size: 34 },
)

const failed = ref(false)

// A new row can reuse the component instance, so reset the failure flag per URL.
watch(
  () => props.src,
  () => {
    failed.value = false
  },
)

const showImage = computed(() => !!props.src && !failed.value)
const style = computed(() => ({ width: `${props.size}px`, height: `${props.size}px` }))
</script>

<template>
  <span class="avatar" :style="style">
    <img
      v-if="showImage"
      :src="src ?? undefined"
      :alt="label ?? `${name} · ${t('common.iconAlt')}`"
      loading="lazy"
      referrerpolicy="no-referrer"
      @error="failed = true"
    />
    <template v-else>{{ initials(name) }}</template>
  </span>
</template>
