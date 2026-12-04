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

// A monogram tinted per name, not one flat grey for every card. The hue is
// derived from the name so it is stable across renders and builds, and it is
// mixed with the theme surface at low strength so it reads as part of the
// palette rather than a random colour.
const hue = computed(() => {
  let h = 0
  for (const ch of props.name) h = (h * 31 + ch.codePointAt(0)!) % 360
  return h
})

const style = computed(() => ({
  width: `${props.size}px`,
  height: `${props.size}px`,
  '--avatar-hue': String(hue.value),
}))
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
