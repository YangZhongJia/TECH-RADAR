<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { SubscriptionStatusData } from '@/types/api'
import DataState from '@/components/DataState.vue'
import { track } from '@/utils/attribution'
import { t } from '@/utils/i18n'
import { usePageMeta, type PageMeta } from '@/utils/seo'

/**
 * The token lives in the fragment so it never reaches the server or an access
 * log via the request line. It is read once, the address bar is rewritten, and
 * the raw value stays in this component's memory for the POST.
 */
type Phase = 'loading' | 'ready' | 'invalid' | 'expired'

const router = useRouter()
const token = ref('')
const phase = ref<Phase>('loading')
const status = ref<SubscriptionStatusData | null>(null)
const busy = ref(false)
const resending = ref(false)
const resent = ref(false)
const errorText = ref<string | null>(null)
const meta = ref<PageMeta | null>(null)

usePageMeta(meta)

function readFragmentToken(): string {
  const hash = window.location.hash.replace(/^#/, '')
  return new URLSearchParams(hash).get('token') ?? ''
}

function frequencyLabel(value: string): string {
  const key = `subscribe.${value}`
  const label = t(key)
  return label === key ? value : label
}

function setMeta(): void {
  meta.value = {
    title: phase.value === 'expired' ? t('subscribe.confirm.expiredTitle') : t('subscribe.confirm.title'),
    description: t('subscribe.confirm.sub'),
    robots: 'noindex,follow',
  }
}

async function loadStatus(): Promise<void> {
  try {
    const res = await api.subscriptionStatus(token.value)
    status.value = res.data
    phase.value = 'ready'
  } catch (err) {
    if (err instanceof ApiError && (err.code === 'TOKEN_EXPIRED' || err.status === 410)) {
      phase.value = 'expired'
    } else if (err instanceof ApiError && (err.code === 'TOKEN_INVALID' || err.status === 404)) {
      phase.value = 'invalid'
    } else {
      phase.value = 'invalid'
      errorText.value = err instanceof ApiError ? err.message : t('subscribe.preferences.loadFailed')
    }
  } finally {
    setMeta()
  }
}

async function onConfirm(): Promise<void> {
  if (busy.value) return
  busy.value = true
  errorText.value = null
  try {
    const res = await api.confirmSubscription(token.value)
    track('subscribe_confirm', { frequency: res.data.frequency })
    await router.replace({ name: 'subscribe-confirmed', query: { frequency: res.data.frequency } })
  } catch (err) {
    if (err instanceof ApiError && (err.code === 'TOKEN_EXPIRED' || err.status === 410)) {
      phase.value = 'expired'
      setMeta()
    } else if (err instanceof ApiError && (err.code === 'TOKEN_INVALID' || err.status === 404)) {
      phase.value = 'invalid'
      setMeta()
    } else {
      errorText.value = err instanceof ApiError ? err.message : t('subscribe.errorFallback')
    }
  } finally {
    busy.value = false
  }
}

async function onResend(): Promise<void> {
  if (resending.value) return
  resending.value = true
  errorText.value = null
  try {
    await api.resendConfirmation(token.value)
    resent.value = true
  } catch (err) {
    errorText.value = err instanceof ApiError ? err.message : t('subscribe.errorFallback')
  } finally {
    resending.value = false
  }
}

onMounted(() => {
  const raw = readFragmentToken()
  // Clear the fragment before any render work so the token is not left in the
  // address bar, history entry, or a screenshot of a shared screen.
  if (window.location.hash) {
    window.history.replaceState(null, '', window.location.pathname + window.location.search)
  }
  token.value = raw
  if (!raw) {
    phase.value = 'invalid'
    setMeta()
    return
  }
  void loadStatus()
})
</script>

<template>
  <div class="page">
    <div class="subscribe-shell">
      <header class="page-head">
        <div>
          <h1 class="page-title">{{ t('subscribe.confirm.title') }}</h1>
          <p class="page-sub">{{ t('subscribe.confirm.sub') }}</p>
        </div>
      </header>

      <DataState v-if="phase === 'loading'" state="loading" />

      <section v-else-if="phase === 'invalid'" class="panel">
        <div class="panel-body empty-block">
          <h2 class="block-title">{{ t('subscribe.confirm.invalidTitle') }}</h2>
          <p>{{ errorText || t('subscribe.confirm.invalidBody') }}</p>
          <RouterLink class="btn btn-ghost btn-sm" to="/subscribe">{{ t('subscribe.title') }}</RouterLink>
        </div>
      </section>

      <section v-else-if="phase === 'expired'" class="panel">
        <div class="panel-body empty-block">
          <h2 class="block-title">{{ t('subscribe.confirm.expiredTitle') }}</h2>
          <p>{{ t('subscribe.confirm.expiredBody') }}</p>
          <p v-if="resent" class="ok-note" role="status">{{ t('subscribe.confirm.resent') }}</p>
          <button v-else type="button" class="btn btn-primary btn-sm" :disabled="resending" @click="onResend">
            {{ resending ? t('subscribe.confirm.resending') : t('subscribe.confirm.resend') }}
          </button>
          <p v-if="errorText" class="error-note" role="alert">{{ errorText }}</p>
        </div>
      </section>

      <section v-else-if="phase === 'ready'" class="panel">
        <div class="panel-body confirm-block">
          <dl class="kv">
            <dt>{{ t('subscribe.confirm.masked') }}</dt>
            <dd>{{ status?.email_masked }}</dd>
            <dt>{{ t('subscribe.confirm.frequency') }}</dt>
            <dd>{{ status ? frequencyLabel(status.frequency) : '—' }}</dd>
          </dl>
          <button type="button" class="btn btn-primary" :disabled="busy" @click="onConfirm">
            {{ busy ? t('subscribe.confirm.working') : t('subscribe.confirm.button') }}
          </button>
          <p v-if="errorText" class="error-note" role="alert">{{ errorText }}</p>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.subscribe-shell {
  max-width: 560px;
  margin: 24px auto 0;
}

.empty-block,
.confirm-block {
  display: grid;
  gap: 12px;
  justify-items: start;
  padding: 24px;
}

.empty-block p {
  margin: 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.65;
}

.block-title {
  margin: 0;
  font-size: 16px;
  font-weight: 640;
}

.kv {
  align-items: baseline;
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
