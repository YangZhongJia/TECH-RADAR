<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import SubscribeForm from '@/components/testing/SubscribeForm.vue'
import { t } from '@/utils/i18n'
import { usePageMeta, type PageMeta } from '@/utils/seo'

const meta = ref<PageMeta | null>(null)

usePageMeta(meta)

onMounted(() => {
  meta.value = {
    title: t('subscribe.title'),
    description: t('subscribe.sub'),
    robots: 'noindex,follow',
    jsonLd: {
      '@context': 'https://schema.org',
      '@type': 'WebPage',
      name: t('subscribe.title'),
      description: t('subscribe.sub'),
    },
  }
})
</script>

<template>
  <div class="page">
    <section class="panel subscribe-hero">
      <div class="hero-copy">
        <span class="chip accent">TECH RADAR · {{ t('nav.testing') }}</span>
        <h1 class="page-title subscribe-title">{{ t('subscribe.title') }}</h1>
        <p class="page-sub">{{ t('subscribe.sub') }}</p>
        <ul class="benefits">
          <li>{{ t('subscribe.benefit1') }}</li>
          <li>{{ t('subscribe.benefit2') }}</li>
          <li>{{ t('subscribe.benefit3') }}</li>
        </ul>
        <RouterLink class="btn btn-ghost btn-sm" to="/testing/tools">{{ t('testing.heroCtaTools') }}</RouterLink>
      </div>

      <div class="panel subscribe-panel">
        <div class="panel-head">
          <h2 class="panel-title">{{ t('subscribe.email') }}</h2>
        </div>
        <div class="panel-body">
          <SubscribeForm source="subscribe_page" />
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.subscribe-hero {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 420px);
  gap: 28px;
  align-items: start;
  padding: 28px;
}

.subscribe-title {
  margin: 12px 0 0;
  font-size: clamp(26px, 3vw, 38px);
}

.benefits {
  margin: 18px 0;
  padding-left: 18px;
  display: grid;
  gap: 7px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}

.benefits li::marker {
  color: var(--accent);
}

.subscribe-panel {
  box-shadow: none;
}

@media (max-width: 900px) {
  .subscribe-hero {
    grid-template-columns: 1fr;
    padding: 20px;
  }
}
</style>
