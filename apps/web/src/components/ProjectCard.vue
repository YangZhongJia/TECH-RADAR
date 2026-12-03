<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import type { ProjectCardData } from '@/types/api'
import { categoryName, formatCompact, formatDelta } from '@/utils/format'
import { topicName } from '@/utils/topics'
import SourceAvatar from '@/components/SourceAvatar.vue'
import { t } from '@/utils/i18n'

const props = defineProps<{ project: ProjectCardData; badgeKey?: string }>()
const emit = defineEmits<{ compare: [slug: string] }>()

const badge = computed(() => {
  // On a topic page the current topic wins, so a card never reads as a different category.
  const key = props.badgeKey ?? props.project.site_topics[0]
  return (key ? topicName(key) : null) ?? categoryName(props.project.category_key)
})

const summary = computed(
  () => props.project.one_liner_zh || props.project.description_zh || t('card.noSummary'),
)
</script>

<template>
  <div class="project-card edge-blue">
    <RouterLink
      :to="`/projects/${project.slug}`"
      style="display: flex; flex-direction: column; gap: 10px; min-width: 0"
    >
      <div class="project-card-head">
        <SourceAvatar :src="project.avatar_url" :name="project.name" :label="`${project.owner} · ${t('common.iconAlt')}`" />
        <div style="min-width: 0">
          <div class="project-card-title">{{ project.name }}</div>
          <div class="project-card-owner">{{ project.owner }}</div>
        </div>
        <span class="chip" style="margin-left: auto">{{ badge }}</span>
      </div>
      <p class="project-card-desc">{{ summary }}</p>
    </RouterLink>

    <div class="project-card-foot" style="flex-wrap: wrap; row-gap: 6px">
      <span class="project-card-stars">★ {{ formatCompact(project.stars) }}</span>
      <span
        v-if="project.stars_delta_24h !== 0"
        class="delta"
        :style="project.stars_delta_24h < 0 ? { color: 'var(--error)' } : undefined"
      >
        {{ formatDelta(project.stars_delta_24h) }}
      </span>
      <button
        type="button"
        class="btn btn-ghost btn-sm"
        style="margin-left: auto"
        :title="`${project.name} · ${t('card.compareAdd')}`"
        @click="emit('compare', project.slug)"
      >
        + {{ t('card.compareAdd') }}
      </button>
      <span v-if="project.primary_language">{{ project.primary_language }}</span>
    </div>
  </div>
</template>

<style scoped>
/* Overrides the global 2px nudge: the lift is the only movement, and the blue
   hairline comes from .edge-blue, which needs a positioned card. */
.project-card {
  position: relative;
  transition: transform 0.22s ease, border-color 0.18s ease;
}

.project-card:hover,
.project-card:focus-within {
  transform: translateY(-4px);
}

.project-card-stars {
  position: relative;
  display: inline-flex;
  gap: 2px;
}

/* Hover-only cue that a star just landed; the rendered count never changes. */
.project-card-stars::after {
  content: '+1';
  position: absolute;
  left: 100%;
  top: -0.15em;
  margin-left: 3px;
  font-size: 10px;
  font-weight: 600;
  color: var(--success);
  opacity: 0;
  pointer-events: none;
}

.project-card:hover .project-card-stars {
  animation: star-pop 0.5s cubic-bezier(0.3, 0.7, 0.3, 1);
}

.project-card:hover .project-card-stars::after {
  animation: star-bump 0.5s ease-out;
}

@keyframes star-pop {
  0%,
  100% {
    transform: scale(1);
  }
  35% {
    transform: scale(1.16);
  }
  65% {
    transform: scale(0.97);
  }
}

@keyframes star-bump {
  0% {
    opacity: 0;
    transform: translateY(3px) scale(0.9);
  }
  30% {
    opacity: 1;
  }
  75% {
    opacity: 0.85;
  }
  100% {
    opacity: 0;
    transform: translateY(-9px) scale(1);
  }
}

@media (prefers-reduced-motion: reduce) {
  .project-card {
    transition: none;
  }

  .project-card:hover,
  .project-card:focus-within {
    transform: none;
  }

  .project-card:hover .project-card-stars,
  .project-card:hover .project-card-stars::after {
    animation: none;
  }
}
</style>
