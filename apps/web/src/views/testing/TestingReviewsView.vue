<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, ApiError } from '@/api/client'
import type { ReviewCardData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import ReviewCard from '@/components/testing/ReviewCard.vue'
import { t } from '@/utils/i18n'
import { usePageMeta, type PageMeta } from '@/utils/seo'

const loading = ref(true)
const error = ref<string | null>(null)
const reviews = ref<ReviewCardData[]>([])
const meta = ref<PageMeta | null>(null)

usePageMeta(meta)

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    const res = await api.testingReviews({ page: 1, page_size: 50 })
    reviews.value = res.data
    meta.value = {
      title: t('testing.reviews.title'),
      description: t('testing.reviews.sub'),
      jsonLd: {
        '@context': 'https://schema.org',
        '@type': 'CollectionPage',
        name: t('testing.reviews.title'),
        description: t('testing.reviews.sub'),
      },
    }
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('testing.loadFailed')
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('testing.reviews.title') }}</h1>
        <p class="page-sub">{{ t('testing.reviews.sub') }}</p>
      </div>
      <span v-if="!loading && !error && reviews.length" class="chip">{{ reviews.length }} {{ t('testing.reviewCount') }}</span>
    </header>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState v-else-if="!reviews.length" state="empty" :title="t('testing.reviews.emptyTitle')" />

    <div v-else class="grid grid-12">
      <div v-for="review in reviews" :key="review.slug" class="col-4">
        <ReviewCard :review="review" />
      </div>
    </div>
  </div>
</template>
