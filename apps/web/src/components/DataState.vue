<script setup lang="ts">
import { t } from '@/utils/i18n'

defineProps<{
  state: 'loading' | 'empty' | 'error' | 'success'
  title?: string
  message?: string
}>()
</script>

<template>
  <div v-if="state === 'loading'" class="state" aria-live="polite">
    <span class="skeleton" style="width: 180px; height: 12px"></span>
    <span class="skeleton" style="width: 240px; height: 12px"></span>
    <span class="skeleton" style="width: 140px; height: 12px"></span>
    <span style="margin-top: 6px">{{ t('state.loading') }}</span>
  </div>
  <div v-else-if="state === 'error'" class="state error" role="alert">
    <strong>{{ title || t('state.error.title') }}</strong>
    <span>{{ message || t('state.error.message') }}</span>
  </div>
  <div v-else-if="state === 'empty'" class="state">
    <strong>{{ title || t('state.empty.title') }}</strong>
    <span>{{ message || t('state.empty.message') }}</span>
  </div>
  <div v-else class="state" style="display: none"></div>
</template>
