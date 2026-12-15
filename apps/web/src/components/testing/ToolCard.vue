<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import type { ToolCardData } from '@/types/api'
import SourceAvatar from '@/components/SourceAvatar.vue'
import ScoreMeter from '@/components/testing/ScoreMeter.vue'
import VerdictBadge from '@/components/testing/VerdictBadge.vue'
import { formatDate } from '@/utils/format'
import { t } from '@/utils/i18n'

const props = withDefaults(defineProps<{ tool: ToolCardData; showScore?: boolean }>(), {
  showScore: true,
})

const priceLabel = computed(() => props.tool.price_note || t(`pricing.${props.tool.pricing_model}`))
const deployLabel = computed(() => t(`deploy.${props.tool.deployment}`))
</script>

<template>
  <article class="tool-card panel">
    <RouterLink :to="`/testing/tools/${tool.slug}`" class="tool-card-link">
      <div class="tool-card-head">
        <SourceAvatar :src="tool.logo_url" :name="tool.name" :size="38" />
        <div class="tool-card-id">
          <h3 class="tool-card-name">{{ tool.name }}</h3>
          <span class="tool-card-vendor">{{ tool.vendor || t('testing.vendorUnknown') }}</span>
        </div>
        <VerdictBadge :verdict="tool.verdict" />
      </div>

      <p class="tool-card-summary">{{ tool.summary_zh }}</p>

      <div class="tool-card-chips">
        <span class="chip">{{ tool.category_name }}</span>
        <span class="chip chip-price" :title="priceLabel">{{ priceLabel }}</span>
        <span class="chip">{{ deployLabel }}</span>
      </div>

      <div class="tool-card-foot">
        <ScoreMeter v-if="showScore" :score="tool.editor_score" />
        <span class="tool-card-verified">
          {{ t('testing.lastVerified') }}
          {{ formatDate(tool.last_verified_at) }}
        </span>
      </div>
    </RouterLink>
  </article>
</template>

<style scoped>
.tool-card {
  padding: 15px 16px;
  min-width: 0;
  transition: border-color 0.18s ease, transform 0.22s ease;
}

.tool-card:hover,
.tool-card:focus-within {
  border-color: var(--border-strong);
  transform: translateY(-3px);
}

.tool-card-link {
  display: flex;
  flex-direction: column;
  gap: 10px;
  height: 100%;
  color: inherit;
}

.tool-card-head {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  min-width: 0;
}

.tool-card-id {
  display: grid;
  gap: 1px;
  min-width: 0;
  margin-right: auto;
}

.tool-card-name {
  font-size: 14.5px;
  font-weight: 620;
  line-height: 1.3;
}

.tool-card-vendor {
  color: var(--muted);
  font-size: 11.5px;
}

.tool-card-summary {
  margin: 0;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.6;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.tool-card-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

/* A price note can be a full sentence ("框架开源免费，但需自备…API Key…").
   The pill shape is for labels, so this one wraps inside the card instead of
   running past its edge, and clamps at three lines with the rest on hover. */
.tool-card-chips .chip-price {
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
  max-width: 100%;
  white-space: normal;
  overflow-wrap: anywhere;
  line-height: 1.5;
  padding: 4px 8px;
  border-radius: var(--radius-sm);
}

.tool-card-foot {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 10px;
  margin-top: auto;
  padding-top: 6px;
  border-top: 1px solid var(--rule);
}

.tool-card-verified {
  color: var(--muted-dim);
  font-size: 10.5px;
  text-align: right;
  line-height: 1.4;
}
</style>
