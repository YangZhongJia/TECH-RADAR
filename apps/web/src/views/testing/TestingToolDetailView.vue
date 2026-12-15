<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { ToolDetailData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import ProjectCard from '@/components/ProjectCard.vue'
import ReviewCard from '@/components/testing/ReviewCard.vue'
import MarkdownBody from '@/components/testing/MarkdownBody.vue'
import ScoreMeter from '@/components/testing/ScoreMeter.vue'
import VerdictBadge from '@/components/testing/VerdictBadge.vue'
import SourceAvatar from '@/components/SourceAvatar.vue'
import { outboundUrl, track } from '@/utils/attribution'
import { formatDate } from '@/utils/format'
import { t } from '@/utils/i18n'
import { usePageMeta, type PageMeta } from '@/utils/seo'

const route = useRoute()
const loading = ref(true)
const error = ref<string | null>(null)
const notFound = ref(false)
const tool = ref<ToolDetailData | null>(null)

const slug = computed(() => String(route.params.slug ?? ''))

const meta = computed<PageMeta | null>(() => {
  const item = tool.value
  if (!item) return null
  return {
    title: item.seo?.title || item.name,
    description: item.seo?.description || item.summary_zh,
    ogType: 'article',
    jsonLd: {
      '@context': 'https://schema.org',
      '@type': 'SoftwareApplication',
      name: item.name,
      description: item.seo?.description || item.summary_zh,
      applicationCategory: item.category_name,
      url: item.website_url,
      ...(item.vendor ? { publisher: { '@type': 'Organization', name: item.vendor } } : {}),
    },
  }
})

usePageMeta(meta)

const priceLabel = computed(() => {
  const item = tool.value
  if (!item) return ''
  return item.price_note || t(`pricing.${item.pricing_model}`)
})

const websiteHref = computed(() => (tool.value ? outboundUrl(tool.value.website_url, tool.value.slug) : '#'))

function onOutbound(): void {
  if (tool.value) track('tool_outbound_click', { tool_slug: tool.value.slug })
}

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  notFound.value = false
  tool.value = null
  try {
    const res = await api.testingTool(slug.value)
    tool.value = res.data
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
      <RouterLink to="/testing/tools">{{ t('nav.tools') }}</RouterLink>
      <span aria-hidden="true">/</span>
      <span aria-current="page">{{ tool?.name ?? slug }}</span>
    </nav>

    <DataState v-if="loading" state="loading" />
    <DataState v-else-if="error" state="error" :message="error" />
    <DataState
      v-else-if="notFound || !tool"
      state="empty"
      :title="t('testing.notFoundTitle')"
      :message="t('testing.notFoundPrefix') + slug"
    />

    <template v-else>
      <div class="detail-hero">
        <section class="panel detail-hero-main">
          <div class="tool-head">
            <SourceAvatar :src="tool.logo_url" :name="tool.name" :size="52" />
            <div class="tool-head-copy">
              <h1 class="detail-title">{{ tool.name }}</h1>
              <p class="tool-head-vendor">
                {{ tool.vendor || t('testing.vendorUnknown') }} · {{ tool.category_name }}
              </p>
            </div>
            <VerdictBadge :verdict="tool.verdict" />
            <span v-if="tool.sponsor_label" class="chip warning">{{ tool.sponsor_label }}</span>
          </div>

          <p class="tool-summary">{{ tool.summary_zh }}</p>

          <div class="detail-meta">
            <span class="chip">{{ priceLabel }}</span>
            <span class="chip">{{ t(`deploy.${tool.deployment}`) }}</span>
            <span class="chip">
              {{ t('testing.lastVerified') }} {{ formatDate(tool.last_verified_at) }}
            </span>
            <span v-if="tool.tested_at" class="chip">
              {{ t('testing.testedAt') }} {{ formatDate(tool.tested_at) }}
            </span>
          </div>
        </section>

        <aside class="panel quick-facts">
          <div class="panel-head">
            <h2 class="panel-title">{{ t('testing.quickFacts') }}</h2>
          </div>
          <div class="panel-body">
            <dl class="kv">
              <dt>{{ t('testing.price') }}</dt>
              <dd>{{ priceLabel }}</dd>
              <dt>{{ t('testing.deployment') }}</dt>
              <dd>{{ t(`deploy.${tool.deployment}`) }}</dd>
              <dt>{{ t('testing.score') }}</dt>
              <dd><ScoreMeter :score="tool.editor_score" :label="t('testing.score')" /></dd>
              <dt>{{ t('testing.lastVerified') }}</dt>
              <dd>{{ formatDate(tool.last_verified_at) }}</dd>
            </dl>
            <div class="quick-actions">
              <a
                class="btn btn-primary btn-sm"
                :href="websiteHref"
                target="_blank"
                rel="noopener noreferrer"
                @click="onOutbound"
              >
                {{ t('testing.visitWebsite') }} ↗
              </a>
              <a
                v-if="tool.repo_url"
                class="btn btn-ghost btn-sm"
                :href="tool.repo_url"
                target="_blank"
                rel="noopener noreferrer"
              >
                {{ t('testing.github') }} ↗
              </a>
            </div>
          </div>
        </aside>
      </div>

      <section class="panel conclusion">
        <div class="panel-body">
          <h2 class="block-title">{{ t('testing.conclusion') }}</h2>
          <p class="verdict-line">{{ t(`testing.verdictLine.${tool.verdict}`) }}</p>
        </div>
      </section>

      <div class="grid grid-12">
        <section class="col-6 panel">
          <div class="panel-head"><h2 class="panel-title">{{ t('testing.bestFor') }}</h2></div>
          <div class="panel-body">
            <ul v-if="tool.best_for.length" class="fact-list">
              <li v-for="item in tool.best_for" :key="item">{{ item }}</li>
            </ul>
            <p v-else class="empty-note">—</p>
          </div>
        </section>
        <section class="col-6 panel">
          <div class="panel-head"><h2 class="panel-title">{{ t('testing.notFor') }}</h2></div>
          <div class="panel-body">
            <ul v-if="tool.not_for.length" class="fact-list">
              <li v-for="item in tool.not_for" :key="item">{{ item }}</li>
            </ul>
            <p v-else class="empty-note">—</p>
          </div>
        </section>
      </div>

      <section class="panel block">
        <div class="panel-head"><h2 class="panel-title">{{ t('testing.features') }}</h2></div>
        <div class="panel-body">
          <div v-if="tool.features.length" class="feature-list">
            <div v-for="feature in tool.features" :key="feature.title" class="feature">
              <h3 class="feature-title">{{ feature.title }}</h3>
              <p class="feature-body">{{ feature.body }}</p>
            </div>
          </div>
          <p v-else class="empty-note">{{ t('testing.noFeatures') }}</p>
        </div>
      </section>

      <div class="grid grid-12">
        <section class="col-6 panel">
          <div class="panel-head"><h2 class="panel-title">{{ t('testing.pros') }}</h2></div>
          <div class="panel-body">
            <ul class="fact-list pros">
              <li v-for="item in tool.pros" :key="item">{{ item }}</li>
            </ul>
          </div>
        </section>
        <section class="col-6 panel">
          <div class="panel-head"><h2 class="panel-title">{{ t('testing.cons') }}</h2></div>
          <div class="panel-body">
            <ul class="fact-list cons">
              <li v-for="item in tool.cons" :key="item">{{ item }}</li>
            </ul>
          </div>
        </section>
      </div>

      <section class="panel block">
        <div class="panel-head">
          <h2 class="panel-title">{{ tool.name }}</h2>
        </div>
        <div class="panel-body">
          <MarkdownBody :text="tool.description_md_zh" />
        </div>
      </section>

      <section v-if="tool.reviews.length" class="block">
        <div class="section-head">
          <h2 class="section-title">{{ t('testing.relatedReviews') }}</h2>
        </div>
        <div class="grid grid-12">
          <div v-for="review in tool.reviews" :key="review.slug" class="col-4">
            <ReviewCard :review="review" />
          </div>
        </div>
      </section>

      <section v-if="tool.project" class="panel block">
        <div class="panel-head"><h2 class="panel-title">{{ t('testing.sources') }}</h2></div>
        <div class="panel-body">
          <ProjectCard :project="tool.project" />
        </div>
      </section>

      <section class="panel block">
        <div class="panel-body sources">
          <h2 class="block-title">{{ t('testing.sources') }}</h2>
          <p class="source-line">
            <span>{{ t('testing.website') }}</span>
            <a :href="websiteHref" target="_blank" rel="noopener noreferrer" @click="onOutbound">{{ tool.website_url }}</a>
          </p>
          <p v-if="tool.repo_url" class="source-line">
            <span>{{ t('testing.github') }}</span>
            <a :href="tool.repo_url" target="_blank" rel="noopener noreferrer">{{ tool.repo_url }}</a>
          </p>
          <p class="source-line">
            <span>{{ t('testing.lastVerified') }}</span>
            <span>{{ t('testing.verifiedOn').replace('{date}', formatDate(tool.last_verified_at)) }}</span>
          </p>
        </div>
      </section>

      <section class="panel cta-block">
        <div>
          <h2 class="section-title">{{ t('testing.subscribeTitle') }}</h2>
          <p class="section-sub">{{ t('testing.subscribeSub') }}</p>
        </div>
        <div class="cta-actions">
          <a class="btn btn-primary" :href="websiteHref" target="_blank" rel="noopener noreferrer" @click="onOutbound">
            {{ t('testing.visitWebsite') }} ↗
          </a>
          <RouterLink class="btn btn-ghost" to="/subscribe">{{ t('testing.subscribeUpdates') }}</RouterLink>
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

.tool-head {
  display: flex;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 12px;
}

.tool-head-copy {
  margin-right: auto;
  min-width: 0;
}

.tool-head-vendor {
  margin: 4px 0 0;
  color: var(--muted);
  font-size: 12.5px;
}

.tool-summary {
  margin: 14px 0 0;
  color: var(--muted);
  font-size: 13.5px;
  line-height: 1.65;
}

.quick-facts .kv {
  align-items: start;
}

.quick-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 16px;
}

.conclusion {
  margin-top: var(--gap);
}

.block-title {
  margin: 0 0 6px;
  font-size: 14px;
  font-weight: 620;
}

.verdict-line {
  margin: 0;
  font-size: 14.5px;
  font-weight: 560;
  line-height: 1.6;
}

.block {
  margin-top: var(--gap);
}

.grid + .block,
.block + .grid,
.grid + .grid {
  margin-top: var(--gap);
}

.fact-list {
  margin: 0;
  padding-left: 18px;
  display: grid;
  gap: 6px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}

.pros li::marker {
  color: var(--success);
}

.cons li::marker {
  color: var(--error);
}

.feature-list {
  display: grid;
  gap: 14px;
}

.feature-title {
  margin: 0;
  font-size: 13.5px;
  font-weight: 620;
}

.feature-body {
  margin: 4px 0 0;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.65;
}

.empty-note {
  margin: 0;
  color: var(--muted-dim);
  font-size: 12.5px;
}

.section-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 12px;
}

.section-title {
  margin: 0;
  font-size: 17px;
  font-weight: 640;
}

.section-sub {
  margin: 4px 0 0;
  color: var(--muted);
  font-size: 12.5px;
}

.sources {
  display: grid;
  gap: 7px;
}

.source-line {
  display: flex;
  gap: 10px;
  margin: 0;
  color: var(--muted);
  font-size: 12px;
  overflow-wrap: anywhere;
}

.source-line > span:first-child {
  flex: 0 0 76px;
  color: var(--muted-dim);
}

.source-line a {
  color: var(--accent);
}

.cta-block {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-top: var(--gap);
  padding: 20px 22px;
}

.cta-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
</style>
