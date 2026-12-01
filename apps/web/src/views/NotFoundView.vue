<script setup lang="ts">
import { RouterLink } from 'vue-router'
import { t } from '@/utils/i18n'
</script>

<template>
  <div class="page">
    <div class="panel">
      <div class="state">
        <strong style="font-family: var(--font-mono); font-size: 44px; letter-spacing: 0.06em">404</strong>
        <strong>{{ t('notFound.title') }}</strong>
        <span>{{ t('notFound.message') }}</span>
        <div style="display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; margin-top: 10px">
          <RouterLink class="btn btn-primary btn-sm" to="/">{{ t('notFound.home') }}</RouterLink>
          <RouterLink class="btn btn-ghost btn-sm" to="/projects">{{ t('notFound.browse') }}</RouterLink>
        </div>
      </div>
    </div>
  </div>
</template>
