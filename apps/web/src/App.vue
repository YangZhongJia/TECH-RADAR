<script setup lang="ts">
import { RouterView, useRoute } from 'vue-router'
import { computed } from 'vue'
import AppShell from '@/layouts/AppShell.vue'
import BinaryBackdrop from '@/components/BinaryBackdrop.vue'
import { localeSignal } from '@/utils/i18n'

const route = useRoute()
const isAdmin = computed(() => route.path.startsWith('/admin'))

// Each page fetches its data once on mount, and the API answers in the
// requested language. Keying the view by locale remounts it on a switch, so
// the copy is refetched instead of leaving the previous language on screen.
const viewKey = computed(() => `${route.fullPath}::${localeSignal.value}`)
</script>

<template>
  <BinaryBackdrop />
  <RouterView v-if="isAdmin" :key="viewKey" />
  <AppShell v-else>
    <RouterView :key="viewKey" />
  </AppShell>
</template>
