<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRefreshOnVisible } from '@/composables/useRefreshOnVisible'
import { useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { RankingData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { formatCompact, formatDate, formatDelta, shortWindow } from '@/utils/format'
import SourceAvatar from '@/components/SourceAvatar.vue'
import { t } from '@/utils/i18n'
import { rankingName } from '@/utils/labels'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const error = ref<string | null>(null)
const rankings = ref<RankingData[]>([])
const active = ref<string>(String(route.query.type ?? ''))

const tabs = computed(() => rankings.value.map((r) => ({ key: r.key, name: r.name })))


const current = computed<RankingData | undefined>(
  () => rankings.value.find((r) => r.key === active.value) ?? rankings.value[0],
)

async function load() {
  loading.value = true
  error.value = null
  try {
    const res = await api.rankings()
    rankings.value = res.data
    if (!active.value && res.data[0]) active.value = res.data[0].key
    if (!res.data.length) error.value = null
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('rankings.loadFailed')
  } finally {
    loading.value = false
  }
}

function select(key: string) {
  active.value = key
  router.replace({ query: { type: key } })
}

watch(
  () => route.query.type,
  (value) => {
    if (value) active.value = String(value)
  },
)

onMounted(load)
useRefreshOnVisible(load)
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <h1 class="page-title">{{ t('rankings.title') }}</h1>
        <p class="page-sub">{{ t('rankings.subtitle') }}</p>
      </div>
    </header>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState
      v-else-if="!rankings.length"
      state="empty"
      :title="t('rankings.emptyTitle')"
      :message="t('rankings.emptyMessage')"
    />
    <template v-else>
      <div class="tabs" role="tablist" style="margin-bottom: 16px">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          class="tab"
          :class="{ active: active === tab.key }"
          role="tab"
          :aria-selected="active === tab.key"
          @click="select(tab.key)"
        >
          {{ rankingName(tab.key, tab.name) }}
        </button>
      </div>

      <div v-if="current" class="grid grid-12">
        <div class="col-8">
          <div class="panel">
            <div class="panel-head">
              <h2 class="panel-title">{{ rankingName(current.key, current.name) }}</h2>
              <span class="chip" style="margin-left: auto">{{ shortWindow(current.window_key) }} {{ t('rankings.windowChip') }}</span>
            </div>
            <div class="table-wrap">
              <table class="table">
                <thead>
                  <tr>
                    <th style="width: 44px">#</th>
                    <th>{{ t('rankings.colName') }}</th>
                    <th>{{ t('rankings.colNote') }}</th>
                    <th class="num">{{ current.entity_type === 'project' ? 'Star' : t('rankings.colAttentionScore') }}</th>
                    <th class="num">{{ t('rankings.colChange') }}</th>
                    <th class="num">{{ t('rankings.colScore') }}</th>
                  </tr>
                </thead>
                <Transition name="rank-swap" mode="out-in">
                  <tbody :key="current.key">
                    <tr
                      v-for="(entry, index) in current.entries"
                      :key="`${entry.entity_type}-${entry.slug}`"
                      :style="{ '--i': Math.min(index, 6) }"
                    >
                      <td class="num" style="text-align: left">{{ entry.rank }}</td>
                      <td>
                        <RouterLink
                          :to="`/${entry.entity_type === 'project' ? 'projects' : entry.entity_type === 'agent' ? 'agents' : 'models'}/${entry.slug}`"
                          style="display: flex; align-items: center; gap: 8px"
                        >
                          <SourceAvatar :src="entry.avatar_url" :name="entry.name" :size="26" />
                          <span style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis">{{ entry.name }}</span>
                        </RouterLink>
                      </td>
                      <td style="color: var(--muted); font-size: 12px; max-width: 240px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap">
                        {{ entry.subtitle || '—' }}
                      </td>
                      <td class="num" :class="{ 'rank-heat': entry.rank <= 3 }">{{ entry.metric_label === 'Star' ? formatCompact(entry.metric_value) : entry.metric_value?.toFixed(1) ?? '—' }}</td>
                      <td
                        class="num"
                        :class="{ 'rank-heat': entry.rank <= 3 }"
                        :style="{ color: entry.trend === 'up' ? 'var(--success)' : entry.trend === 'down' ? 'var(--error)' : 'var(--muted-dim)' }"
                      >
                        {{ entry.delta ? formatDelta(entry.delta) : '—' }}
                      </td>
                      <td class="num">{{ entry.score.toFixed(1) }}</td>
                    </tr>
                    <tr v-if="!current.entries.length">
                      <td colspan="6">
                        <DataState state="empty" :title="t('rankings.emptyRowTitle')" :message="t('rankings.emptyRowMessage')" />
                      </td>
                    </tr>
                  </tbody>
                </Transition>
              </table>
            </div>
            <p class="chart-note">{{ t('note.coverage') }}</p>
          </div>
        </div>

        <div class="col-4">
          <div class="panel">
            <div class="panel-head"><h2 class="panel-title">{{ t('rankings.methodologyTitle') }}</h2></div>
            <div class="panel-body">
              <p style="font-size: 12.5px; color: var(--muted); line-height: 1.7">
                {{ current.description || t('rankings.descriptionFallback') }}
              </p>
              <dl class="kv" style="margin-top: 14px">
                <dt>{{ t('rankings.statWindow') }}</dt>
                <dd>{{ shortWindow(current.window_key) }}（{{ formatDate(current.window_start) }} → {{ formatDate(current.window_end) }}）</dd>
                <dt>{{ t('rankings.calculatedAt') }}</dt>
                <dd>{{ formatDate(current.calculated_at, true) }}</dd>
                <dt>{{ t('rankings.entityType') }}</dt>
                <dd>{{ current.entity_type }}</dd>
              </dl>
              <p style="font-size: 11.5px; color: var(--muted-dim); margin-top: 14px">
                {{ t('rankings.weightNote') }}
              </p>
            </div>
          </div>
          <div class="panel" style="margin-top: var(--gap)">
            <div class="panel-head"><h2 class="panel-title">{{ t('rankings.tipsTitle') }}</h2></div>
            <div class="panel-body" style="font-size: 12.5px; color: var(--muted); display: grid; gap: 8px">
              <p>{{ t('rankings.tipAgent') }}</p>
              <p>{{ t('rankings.tipModel') }}</p>
              <p>{{ t('rankings.tipStars') }}</p>
            </div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
/* Heat shimmer: only the metric cell of ranks 1-3 carries it, and the sweep is a
   background-position move so no box geometry is touched. */
.table td.rank-heat {
  position: relative;
}

/* The metric and delta cells sit side by side, so edge-to-edge lines join into
   one continuous sweep across the value cluster. */
.table td.rank-heat::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: 3px;
  height: 1px;
  background: linear-gradient(90deg, transparent, color-mix(in srgb, var(--accent) 60%, transparent), transparent);
  background-size: 60% 100%;
  background-repeat: no-repeat;
  opacity: 0.8;
  animation: rank-shimmer 3.6s linear infinite;
  pointer-events: none;
}

@keyframes rank-shimmer {
  from {
    background-position: -60% 0;
  }
  to {
    background-position: 160% 0;
  }
}

/* Tab change: the old table body fades out, the new one slides in cell by cell.
   The root animation is what Vue measures for the enter duration; the stagger
   itself lives on the cells. */
.rank-swap-leave-active {
  transition: opacity 0.14s ease;
}

.rank-swap-leave-to {
  opacity: 0;
}

.rank-swap-enter-active {
  animation: rank-group-in 0.5s ease both;
}

.rank-swap-enter-active > tr > td {
  animation: rank-cell-in 0.26s cubic-bezier(0.2, 0.7, 0.3, 1) both;
  animation-delay: calc(var(--i, 0) * 40ms);
}

@keyframes rank-group-in {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes rank-cell-in {
  from {
    opacity: 0;
    transform: translateX(8px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .table td.rank-heat::after {
    animation: none;
    opacity: 0;
  }

  .rank-swap-leave-active {
    transition: none;
  }

  .rank-swap-enter-active {
    animation: none;
  }

  .rank-swap-enter-active > tr > td {
    animation: none;
  }
}
</style>
