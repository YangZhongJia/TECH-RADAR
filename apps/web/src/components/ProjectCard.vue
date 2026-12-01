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
  <div class="project-card">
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
      <span>★ {{ formatCompact(project.stars) }}</span>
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
