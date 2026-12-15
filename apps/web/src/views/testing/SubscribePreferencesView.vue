<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import DataState from '@/components/DataState.vue'
import { track } from '@/utils/attribution'
import { t } from '@/utils/i18n'
import { usePageMeta, type PageMeta } from '@/utils/seo'

const router = useRouter()

const FREQUENCIES = [
  { key: 'weekly', label: 'subscribe.weekly' },
  { key: 'daily', label: 'subscribe.daily' },
  { key: 'major', label: 'subscribe.major' },
] as const

const INTERESTS = [
  { key: 'ai_testing_tools', label: 'subscribe.interest.tools' },
  { key: 'ai_testing_practice', label: 'subscribe.interest.practice' },
  { key: 'industry', label: 'subscribe.interest.industry' },
] as const

type Phase = 'loading' | 'ready' | 'invalid'

const token = ref('')
const phase = ref<Phase>('loading')
const emailMasked = ref('')
const frequency = ref('weekly')
const interests = ref<string[]>(['ai_testing_tools'])
const saving = ref(false)
const saved = ref(false)
const errorText = ref<string | null>(null)
const confirmUnsubscribe = ref(false)
const unsubscribing = ref(false)
const meta = ref<PageMeta | null>(null)

usePageMeta(meta)

function readFragmentToken(): string {
  const hash = window.location.hash.replace(/^#/, '')
  return new URLSearchParams(hash).get('token') ?? ''
}

function setMeta(): void {
  meta.value = {
    title: t('subscribe.preferences.title'),
    description: t('subscribe.preferences.sub'),
    robots: 'noindex,follow',
  }
}

function toggleInterest(key: string): void {
  interests.value = interests.value.includes(key)
    ? interests.value.filter((item) => item !== key)
    : [...interests.value, key]
}

async function load(): Promise<void> {
  try {
    const statusRes = await api.subscriptionStatus(token.value)
    emailMasked.value = statusRes.data.email_masked
    frequency.value = statusRes.data.frequency
    try {
      const prefRes = await api.subscriptionPreferences(token.value)
      frequency.value = prefRes.data.frequency || frequency.value
      if (prefRes.data.interests?.length) interests.value = prefRes.data.interests
    } catch {
      // The status endpoint is enough to render; interests keep their default.
    }
    phase.value = 'ready'
  } catch (err) {
    phase.value = 'invalid'
    errorText.value = err instanceof ApiError && err.status !== 404 ? err.message : null
  } finally {
    setMeta()
  }
}

async function onSave(): Promise<void> {
  if (saving.value) return
  saving.value = true
  saved.value = false
  errorText.value = null
  try {
    await api.updatePreferences(token.value, frequency.value, interests.value)
    saved.value = true
  } catch (err) {
    errorText.value = err instanceof ApiError ? err.message : t('subscribe.errorFallback')
  } finally {
    saving.value = false
  }
}

async function onUnsubscribe(): Promise<void> {
  if (unsubscribing.value) return
  unsubscribing.value = true
  errorText.value = null
  try {
    await api.unsubscribe(token.value)
    track('unsubscribe', { source: 'preferences' })
    confirmUnsubscribe.value = false
    await router.replace({ name: 'subscribe-unsubscribed' })
  } catch (err) {
    errorText.value = err instanceof ApiError ? err.message : t('subscribe.errorFallback')
  } finally {
    unsubscribing.value = false
  }
}

onMounted(() => {
  const raw = readFragmentToken()
  if (window.location.hash) {
    window.history.replaceState(null, '', window.location.pathname + window.location.search)
  }
  token.value = raw
  if (!raw) {
    phase.value = 'invalid'
    setMeta()
    return
  }
  void load()
})
</script>

<template>
  <div class="page">
    <div class="pref-shell">
      <header class="page-head">
        <div>
          <h1 class="page-title">{{ t('subscribe.preferences.title') }}</h1>
          <p class="page-sub">{{ t('subscribe.preferences.sub') }}</p>
        </div>
      </header>

      <DataState v-if="phase === 'loading'" state="loading" />

      <section v-else-if="phase === 'invalid'" class="panel">
        <div class="panel-body pref-invalid">
          <p class="error-note">{{ errorText || t('subscribe.preferences.needToken') }}</p>
          <RouterLink class="btn btn-ghost btn-sm" to="/subscribe">{{ t('subscribe.title') }}</RouterLink>
        </div>
      </section>

      <template v-else>
        <section class="panel">
          <div class="panel-body pref-body">
            <dl class="kv">
              <dt>{{ t('subscribe.preferences.masked') }}</dt>
              <dd>{{ emailMasked }}</dd>
            </dl>

            <fieldset class="pref-group">
              <legend class="pref-legend">{{ t('subscribe.frequency') }}</legend>
              <div class="pref-chips">
                <label v-for="item in FREQUENCIES" :key="item.key" class="pref-chip" :class="{ active: frequency === item.key }">
                  <input v-model="frequency" type="radio" name="frequency" :value="item.key" :disabled="saving" />
                  <span>{{ t(item.label) }}</span>
                </label>
              </div>
            </fieldset>

            <fieldset class="pref-group">
              <legend class="pref-legend">{{ t('subscribe.interests') }}</legend>
              <div class="pref-chips">
                <label v-for="item in INTERESTS" :key="item.key" class="pref-chip" :class="{ active: interests.includes(item.key) }">
                  <input
                    type="checkbox"
                    :checked="interests.includes(item.key)"
                    :disabled="saving"
                    @change="toggleInterest(item.key)"
                  />
                  <span>{{ t(item.label) }}</span>
                </label>
              </div>
            </fieldset>

            <div class="pref-actions">
              <button type="button" class="btn btn-primary" :disabled="saving" @click="onSave">
                {{ saving ? t('subscribe.preferences.saving') : t('subscribe.preferences.save') }}
              </button>
              <button type="button" class="btn btn-ghost btn-sm" :disabled="unsubscribing" @click="confirmUnsubscribe = true">
                {{ t('subscribe.preferences.unsubscribe') }}
              </button>
            </div>

            <p v-if="saved" class="ok-note" role="status" aria-live="polite">{{ t('subscribe.preferences.saved') }}</p>
            <p v-if="errorText" class="error-note" role="alert">{{ errorText }}</p>
          </div>
        </section>
      </template>

      <ConfirmDialog
        :open="confirmUnsubscribe"
        :title="t('subscribe.preferences.unsubscribeTitle')"
        :body="t('subscribe.preferences.unsubscribeBody')"
        :confirm-label="t('subscribe.preferences.unsubscribe')"
        :busy="unsubscribing"
        danger
        @confirm="onUnsubscribe"
        @cancel="confirmUnsubscribe = false"
      />
    </div>
  </div>
</template>

<style scoped>
.pref-shell {
  max-width: 640px;
  margin: 20px auto 0;
}

.pref-body {
  display: grid;
  gap: 18px;
  padding: 22px;
}

.pref-invalid {
  display: grid;
  gap: 12px;
  justify-items: start;
  padding: 22px;
}

.pref-group {
  border: 0;
  padding: 0;
  margin: 0;
  display: grid;
  gap: 8px;
}

.pref-legend {
  padding: 0;
  color: var(--muted);
  font-size: 12px;
}

.pref-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.pref-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 12px;
  border: 1px solid var(--border);
  border-radius: 999px;
  color: var(--muted);
  font-size: 12.5px;
  cursor: pointer;
  transition: border-color 0.16s ease, color 0.16s ease, background-color 0.16s ease;
}

.pref-chip.active {
  border-color: rgba(59, 130, 246, 0.45);
  background: var(--accent-soft);
  color: var(--fg);
}

.pref-chip input {
  accent-color: var(--accent);
}

.pref-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.ok-note {
  margin: 0;
  color: var(--success);
  font-size: 12.5px;
}

.error-note {
  margin: 0;
  color: var(--error);
  font-size: 12.5px;
}
</style>
