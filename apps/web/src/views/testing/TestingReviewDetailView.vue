<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { TestingReviewDetailData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import MarkdownBody from '@/components/testing/MarkdownBody.vue'
import ReviewCard from '@/components/testing/ReviewCard.vue'
import SubscribeForm from '@/components/testing/SubscribeForm.vue'
import ToolCard from '@/components/testing/ToolCard.vue'
import VerdictBadge from '@/components/testing/VerdictBadge.vue'
import { track } from '@/utils/attribution'
import { formatDate } from '@/utils/format'
import { t } from '@/utils/i18n'
import { usePageMeta, type PageMeta } from '@/utils/seo'

const route = useRoute()
const loading = ref(true)
const error = ref<string | null>(null)
const notFound = ref(false)
const review = ref<TestingReviewDetailData | null>(null)

const slug = computed(() => String(route.params.slug ?? ''))

const meta = computed<PageMeta | null>(() => {
  const item = review.value
  if (!item) return null
  return {
    title: item.seo?.title || item.title,
    description: item.seo?.description || item.dek || item.title,
    ogType: 'article',
    ogImage: item.cover_image_url ?? undefined,
    jsonLd: {
      '@context': 'https://schema.org',
      '@type': 'Article',
      headline: item.title,
      description: item.seo?.description || item.dek || item.title,
      datePublished: item.published_at,
      dateModified: item.published_at,
      author: { '@type': 'Person', name: item.author },
      ...(item.cover_image_url ? { image: item.cover_image_url } : {}),
    },
  }
})

usePageMeta(meta)

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  notFound.value = false
  review.value = null
  try {
    const res = await api.testingReview(slug.value)
    review.value = res.data
    track('review_view', { review_slug: res.data.slug })
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) notFound.value = true
    else error.value = err instanceof ApiError ? err.message : t('testing.loadFailed')
  } finally {
    loading.value = false
  }
}

watch(slug, load, { immediate: true })
</script>

<template>
  <div class="page">
    <nav class="crumbs" aria-label="breadcrumb">
      <RouterLink to="/testing">{{ t('nav.testing') }}</RouterLink>
      <span aria-hidden="true">/</span>
      <RouterLink to="/testing/reviews">{{ t('nav.reviews') }}</RouterLink>
      <span aria-hidden="true">/</span>
      <span aria-current="page">{{ review?.title ?? slug }}</span>
    </nav>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState
      v-else-if="notFound || !review"
      state="empty"
      :title="t('testing.notFoundTitle')"
      :message="t('testing.notFoundPrefix') + slug"
    />

    <template v-else>
      <article class="review-hero panel">
        <div class="review-hero-body">
          <div class="detail-meta">
            <VerdictBadge :verdict="review.verdict" />
            <span v-if="review.tool_name" class="chip">{{ review.tool_name }}</span>
            <span v-if="review.tested_at" class="chip">
              {{ t('testing.testedAt') }} {{ formatDate(review.tested_at) }}
            </span>
          </div>
          <h1 class="detail-title">{{ review.title }}</h1>
          <p v-if="review.dek" class="review-dek">{{ review.dek }}</p>
          <p class="review-byline">
            {{ t('testing.review.author') }} · {{ review.author }}
            <span v-if="review.published_at"> · {{ formatDate(review.published_at) }}</span>
          </p>
        </div>
        <img
          v-if="review.cover_image_url"
          class="review-hero-cover"
          :src="review.cover_image_url"
          :alt="review.title"
          loading="lazy"
        />
      </article>

      <div class="grid grid-12 review-layout">
        <section class="col-8 panel">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('testing.review.body') }}</h2>
          </div>
          <div class="panel-body">
            <MarkdownBody :text="review.body_md" />
          </div>
        </section>

        <aside class="col-4 review-side">
          <div v-if="review.tool" class="panel">
            <div class="panel-head"><h2 class="panel-title">{{ t('testing.viewTool') }}</h2></div>
            <div class="panel-body">
              <ToolCard :tool="review.tool" />
            </div>
          </div>

          <div
            v-if="review.tool && ((review.tool.best_for?.length ?? 0) || (review.tool.not_for?.length ?? 0))"
            class="panel"
          >
            <div class="panel-body">
              <template v-if="review.tool.best_for?.length">
                <h2 class="block-title">{{ t('testing.bestFor') }}</h2>
                <ul class="fact-list">
                  <li v-for="item in review.tool.best_for" :key="item">{{ item }}</li>
                </ul>
              </template>
              <template v-if="review.tool.not_for?.length">
                <h2 class="block-title" style="margin-top: 12px">{{ t('testing.notFor') }}</h2>
                <ul class="fact-list">
                  <li v-for="item in review.tool.not_for" :key="item">{{ item }}</li>
                </ul>
              </template>
            </div>
          </div>

          <div v-if="Object.keys(review.test_env || {}).length" class="panel">
            <div class="panel-head"><h2 class="panel-title">{{ t('testing.review.env') }}</h2></div>
            <div class="panel-body">
              <dl class="kv">
                <template v-for="(value, key) in review.test_env" :key="key">
                  <dt>{{ key }}</dt>
                  <dd>{{ value }}</dd>
                </template>
              </dl>
            </div>
          </div>
        </aside>
      </div>

      <section class="panel subscribe-block">
        <div>
          <h2 class="block-title">{{ t('testing.subscribeTitle') }}</h2>
          <p class="section-sub">{{ t('testing.subscribeSub') }}</p>
        </div>
        <SubscribeForm source="testing_review" compact />
      </section>

      <section v-if="review.related?.length" class="block">
        <div class="section-head">
          <h2 class="section-title">{{ t('testing.relatedReviews') }}</h2>
        </div>
        <div class="grid grid-12">
          <div v-for="item in review.related" :key="item.slug" class="col-4">
            <ReviewCard :review="item" />
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.crumbs {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-bottom: 14px;
  color: var(--muted-dim);
  font-size: 12px;
}

.crumbs a:hover {
  color: var(--accent);
}

.review-hero {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 280px;
  gap: 20px;
  overflow: hidden;
}

.review-hero-body {
  padding: 24px;
  display: grid;
  gap: 4px;
}

.review-dek {
  margin: 12px 0 0;
  color: var(--muted);
  font-size: 14px;
  line-height: 1.65;
}

.review-byline {
  margin: 12px 0 0;
  color: var(--muted-dim);
  font-size: 11.5px;
}

.review-hero-cover {
  width: 100%;
  height: 100%;
  object-fit: cover;
  border-left: 1px solid var(--border);
}

.review-layout {
  margin-top: var(--gap);
}

.review-side {
  display: grid;
  gap: var(--gap);
  align-content: start;
}

.review-side .tool-card {
  border: 0;
  box-shadow: none;
  padding: 0;
}

.block-title {
  margin: 0 0 6px;
  font-size: 13.5px;
  font-weight: 620;
}

.section-sub {
  margin: 4px 0 0;
  color: var(--muted);
  font-size: 12.5px;
}

.fact-list {
  margin: 0;
  padding-left: 18px;
  display: grid;
  gap: 5px;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.6;
}

.subscribe-block {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  margin-top: var(--gap);
  padding: 20px 22px;
}

.block {
  margin-top: var(--gap);
}

.section-head {
  margin-bottom: 12px;
}

.section-title {
  margin: 0;
  font-size: 17px;
  font-weight: 640;
}

@media (max-width: 900px) {
  .review-hero {
    grid-template-columns: 1fr;
  }

  .review-hero-cover {
    border-left: 0;
    border-top: 1px solid var(--border);
    max-height: 220px;
  }
}
</style>
