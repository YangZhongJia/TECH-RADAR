<script setup lang="ts">
import { RouterLink } from 'vue-router'
import type { Topic } from '@/types/api'

withDefaults(defineProps<{ topics: Topic[]; dense?: boolean }>(), { dense: false })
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
        <span class="topic-tile-name">{{ topic.name_zh }}</span>
        <span class="topic-tile-count">
          <span class="rank-metric" :class="{ zero: topic.count === 0 }">{{ topic.count }}</span>
          <span class="topic-tile-unit">项目</span>
        </span>
      </div>
      <p class="topic-tile-desc">{{ topic.description || '暂无描述' }}</p>
      <span class="topic-tile-key">查看项目 →</span>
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
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  min-width: 0;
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
