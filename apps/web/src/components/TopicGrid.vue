<script setup lang="ts">
import { RouterLink } from 'vue-router'
import type { Topic } from '@/types/api'
import { t } from '@/utils/i18n'
import { topicDescription, topicName } from '@/utils/topics'

withDefaults(defineProps<{ topics: Topic[]; dense?: boolean }>(), { dense: false })

// One glyph per topic so sixteen tiles do not all look identical. Keys mirror
// SITE_TOPICS in the API; an unknown key falls back to a generic grid mark.
const topicIcons: Record<string, string> = {
  ai: 'spark',
  'agent-rag': 'nodes',
  'developer-tools': 'terminal',
  mobile: 'phone',
  'self-hosted': 'server',
  'data-engineering': 'database',
  frontend: 'layers',
  security: 'shield',
  backend: 'server',
  testing: 'check',
  ops: 'pulse',
  database: 'database',
  docs: 'book',
  'design-ui': 'pen',
}
</script>

<template>
  <div class="topic-grid" :class="{ dense }">
    <RouterLink
      v-for="topic in topics"
      :key="topic.key"
      :to="`/topics/${topic.key}`"
      class="panel topic-tile"
      :class="{ dense }"
    >
      <div class="topic-tile-head">
        <span class="topic-tile-icon" aria-hidden="true">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
            <path v-if="topicIcons[topic.key] === 'spark'" d="M12 3.5l2.6 5.4 5.9.8-4.3 4.2 1.1 5.9-5.3-2.8-5.3 2.8 1.1-5.9L3.5 9.7l5.9-.8L12 3.5Z" stroke-linejoin="round" />
            <g v-else-if="topicIcons[topic.key] === 'nodes'"><circle cx="6" cy="7" r="2.4" /><circle cx="18" cy="7" r="2.4" /><circle cx="12" cy="17" r="2.4" /><path d="M8 8.6l3 6M16 8.6l-3 6M8.4 7h7.2" stroke-linecap="round" /></g>
            <g v-else-if="topicIcons[topic.key] === 'terminal'"><rect x="3" y="4.5" width="18" height="15" rx="2.5" /><path d="M7 10l3 2.5-3 2.5M13 15h4" stroke-linecap="round" stroke-linejoin="round" /></g>
            <g v-else-if="topicIcons[topic.key] === 'phone'"><rect x="7" y="2.5" width="10" height="19" rx="2.5" /><path d="M10.5 18.5h3" stroke-linecap="round" /></g>
            <g v-else-if="topicIcons[topic.key] === 'server'"><rect x="3.5" y="4" width="17" height="6" rx="2" /><rect x="3.5" y="14" width="17" height="6" rx="2" /><path d="M7 7h.01M7 17h.01" stroke-linecap="round" /></g>
            <g v-else-if="topicIcons[topic.key] === 'database'"><ellipse cx="12" cy="6" rx="7.5" ry="3" /><path d="M4.5 6v12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3V6M4.5 12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3" /></g>
            <g v-else-if="topicIcons[topic.key] === 'layers'"><path d="M12 3.5l8.5 4.5-8.5 4.5L3.5 8 12 3.5Z" stroke-linejoin="round" /><path d="M4 12.5l8 4.2 8-4.2M4 16.8l8 4.2 8-4.2" stroke-linecap="round" stroke-linejoin="round" /></g>
            <g v-else-if="topicIcons[topic.key] === 'shield'"><path d="M12 3l7.5 3v6c0 4.4-3.1 7.6-7.5 9-4.4-1.4-7.5-4.6-7.5-9V6L12 3Z" stroke-linejoin="round" /><path d="M9 12l2.2 2.2L15.5 10" stroke-linecap="round" stroke-linejoin="round" /></g>
            <g v-else-if="topicIcons[topic.key] === 'check'"><rect x="4" y="3.5" width="16" height="17" rx="2.5" /><path d="M8 12.5l2.6 2.6L16 9.5" stroke-linecap="round" stroke-linejoin="round" /></g>
            <g v-else-if="topicIcons[topic.key] === 'pulse'"><path d="M3 12h4l2.5-6 4 12 2.5-6h5" stroke-linecap="round" stroke-linejoin="round" /></g>
            <g v-else-if="topicIcons[topic.key] === 'book'"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5v-15Z" stroke-linejoin="round" /><path d="M4 18.5A2.5 2.5 0 0 1 6.5 16H20" /></g>
            <g v-else-if="topicIcons[topic.key] === 'pen'"><path d="M4 20l4-1 11-11-3-3L5 16l-1 4Z" stroke-linejoin="round" /><path d="M14 6l4 4" stroke-linecap="round" /></g>
            <g v-else><rect x="4" y="4" width="7" height="7" rx="1.5" /><rect x="13" y="4" width="7" height="7" rx="1.5" /><rect x="4" y="13" width="7" height="7" rx="1.5" /><rect x="13" y="13" width="7" height="7" rx="1.5" /></g>
          </svg>
        </span>
        <span class="topic-tile-name">{{ topicName(topic.key) }}</span>
        <span class="topic-tile-count">
          <span class="rank-metric" :class="{ zero: topic.count === 0 }">{{ topic.count }}</span>
          <span class="topic-tile-unit">{{ t('grid.projectsUnit') }}</span>
        </span>
      </div>
      <p class="topic-tile-desc">{{ topicDescription(topic.key, topic.description) || t('grid.noDescription') }}</p>
      <span class="topic-tile-key">{{ t('grid.viewProjects') }}</span>
    </RouterLink>
  </div>
</template>

<style scoped>
.topic-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 268px), 1fr));
  gap: var(--gap);
}

.topic-grid.dense {
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 210px), 1fr));
  gap: 12px;
}

.topic-tile {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 14px 16px;
  min-width: 0;
  transition: border-color 0.18s ease, transform 0.18s ease;
}

.topic-tile.dense {
  padding: 11px 13px;
  gap: 5px;
}

.topic-tile:hover {
  border-color: var(--border-strong);
  transform: translateY(-2px);
}

.topic-tile-head {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.topic-tile-icon {
  flex: none;
  width: 26px;
  height: 26px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  border: 1px solid var(--border);
  background: var(--surface-2);
  color: var(--accent);
}

.topic-tile-name {
  min-width: 0;
  flex: 1;
}

.topic-tile-head .topic-tile-count {
  flex: none;
}

.topic-tile-name {
  font-size: 14.5px;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.topic-tile.dense .topic-tile-name {
  font-size: 13.5px;
}

.topic-tile-count {
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
  flex: none;
}

.topic-tile-count .rank-metric {
  font-size: 14px;
  color: var(--cyan);
}

.topic-tile.dense .topic-tile-count .rank-metric {
  font-size: 13px;
}

.topic-tile-count .rank-metric.zero {
  color: var(--muted-dim);
}

.topic-tile-unit {
  font-size: 11px;
  color: var(--muted-dim);
}

.topic-tile-desc {
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.topic-tile.dense .topic-tile-desc {
  font-size: 12px;
  -webkit-line-clamp: 2;
}

.topic-tile-key {
  margin-top: auto;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--muted-dim);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
