<script setup lang="ts">
import { RouterLink } from 'vue-router'
import type { ReviewCardData } from '@/types/api'
import VerdictBadge from '@/components/testing/VerdictBadge.vue'
import { formatDate } from '@/utils/format'

defineProps<{ review: ReviewCardData }>()
</script>

<template>
  <article class="review-card panel">
    <RouterLink :to="`/testing/reviews/${review.slug}`" class="review-card-link">
      <img
        v-if="review.cover_image_url"
        class="review-card-cover"
        :src="review.cover_image_url"
        :alt="review.title"
        loading="lazy"
      />
      <div class="review-card-body">
        <div class="review-card-meta">
          <VerdictBadge :verdict="review.verdict" size="sm" />
          <span v-if="review.tool_name" class="chip">{{ review.tool_name }}</span>
          <span class="review-card-date">{{ formatDate(review.tested_at || review.published_at) }}</span>
        </div>
        <h3 class="review-card-title">{{ review.title }}</h3>
        <p v-if="review.dek" class="review-card-dek">{{ review.dek }}</p>
        <span class="review-card-author">{{ review.author }}</span>
      </div>
    </RouterLink>
  </article>
</template>

<style scoped>
.review-card {
  padding: 0;
  overflow: hidden;
  min-width: 0;
  transition: border-color 0.18s ease, transform 0.22s ease;
}

.review-card:hover,
.review-card:focus-within {
  border-color: var(--border-strong);
  transform: translateY(-3px);
}

.review-card-link {
  display: flex;
  flex-direction: column;
  height: 100%;
  color: inherit;
}

.review-card-cover {
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  border-bottom: 1px solid var(--border);
}

.review-card-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 15px 16px;
  flex: 1;
}

.review-card-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.review-card-date {
  color: var(--muted-dim);
  font-size: 11px;
  margin-left: auto;
}

.review-card-title {
  font-size: 15px;
  font-weight: 620;
  line-height: 1.4;
  margin: 0;
}

.review-card-dek {
  margin: 0;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.6;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.review-card-author {
  margin-top: auto;
  padding-top: 4px;
  color: var(--muted-dim);
  font-size: 11px;
}
</style>
