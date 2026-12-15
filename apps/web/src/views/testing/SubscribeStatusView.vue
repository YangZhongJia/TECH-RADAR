<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { t } from '@/utils/i18n'
import { usePageMeta, type PageMeta } from '@/utils/seo'

const props = defineProps<{ mode: 'confirmed' | 'unsubscribed' }>()

const meta = ref<PageMeta | null>(null)

const copy = computed(() =>
  props.mode === 'confirmed'
    ? {
        title: t('subscribe.confirmed.title'),
        body: t('subscribe.confirmed.body'),
        cta: t('subscribe.confirmed.cta'),
        to: '/testing/tools',
      }
    : {
        title: t('subscribe.unsubscribed.title'),
        body: t('subscribe.unsubscribed.body'),
        cta: t('subscribe.unsubscribed.cta'),
        to: '/subscribe',
      },
)

usePageMeta(meta)

onMounted(() => {
  meta.value = {
    title: copy.value.title,
    description: copy.value.body,
    robots: 'noindex,follow',
  }
})
</script>

<template>
  <div class="page">
    <section class="panel status-panel">
      <div class="panel-body status-body">
        <span class="status-mark" :class="mode" aria-hidden="true">
          <svg v-if="mode === 'confirmed'" width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <circle cx="12" cy="12" r="9" />
            <path d="m8 12.4 2.8 2.8L16.4 9" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
          <svg v-else width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <circle cx="12" cy="12" r="9" />
            <path d="M8.5 12h7" stroke-linecap="round" />
          </svg>
        </span>
        <h1 class="status-title">{{ copy.title }}</h1>
        <p class="status-body-text">{{ copy.body }}</p>
        <div class="status-actions">
          <RouterLink class="btn btn-primary" :to="copy.to">{{ copy.cta }}</RouterLink>
          <RouterLink class="btn btn-ghost" to="/testing/reviews">{{ t('testing.heroCtaReviews') }}</RouterLink>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.status-panel {
  max-width: 560px;
  margin: 40px auto 0;
}

.status-body {
  display: grid;
  justify-items: center;
  gap: 12px;
  padding: 36px 28px;
  text-align: center;
}

.status-mark {
  display: grid;
  place-items: center;
  width: 56px;
  height: 56px;
  border-radius: 50%;
  border: 1px solid var(--border);
  background: var(--surface-2);
}

.status-mark.confirmed {
  color: var(--success);
  border-color: color-mix(in srgb, var(--success) 40%, var(--border));
}

.status-mark.unsubscribed {
  color: var(--muted);
}

.status-title {
  margin: 4px 0 0;
  font-size: 22px;
  font-weight: 680;
}

.status-body-text {
  margin: 0;
  max-width: 380px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
}

.status-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
  margin-top: 8px;
}
</style>
