<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, ApiError } from '@/api/client'
import { eventAttribution, track } from '@/utils/attribution'
import { t } from '@/utils/i18n'

/**
 * Double opt-in starts here: the POST is only a request, never a subscription.
 * The API always answers `accepted`, so the success copy must not imply that
 * the address exists or that the subscription is live yet.
 */
const props = withDefaults(
  defineProps<{ source: string; interests?: string[]; compact?: boolean }>(),
  { interests: () => ['ai_testing_tools'], compact: false },
)

const uid = `subscribe-${Math.random().toString(36).slice(2, 9)}`
const email = ref('')
const consent = ref(false)
const submitting = ref(false)
const sent = ref(false)
const errorText = ref<string | null>(null)
const statusText = ref('')

const emailValid = computed(() => {
  const value = email.value.trim()
  return value.length >= 5 && value.length <= 320 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)
})

const describedBy = computed(() =>
  errorText.value ? `${uid}-error ${uid}-hint` : `${uid}-hint`,
)

onMounted(() => {
  track('subscribe_view', { location: props.source })
})

async function onSubmit(): Promise<void> {
  if (submitting.value) return
  errorText.value = null
  statusText.value = ''

  if (!emailValid.value) {
    errorText.value = t('subscribe.invalidEmail')
    return
  }
  if (!consent.value) {
    errorText.value = t('subscribe.consentRequired')
    return
  }

  submitting.value = true
  try {
    const attribution = eventAttribution()
    await api.subscribe({
      email: email.value.trim().toLowerCase(),
      frequency: 'weekly',
      interests: props.interests,
      consent: consent.value,
      source: props.source,
      utm: attribution.utm,
      referrer: attribution.referrer,
    })
    sent.value = true
    statusText.value = t('subscribe.successTitle')
    track('subscribe_submit', { location: props.source })
  } catch (err) {
    errorText.value = err instanceof ApiError ? err.message : t('subscribe.errorFallback')
  } finally {
    submitting.value = false
  }
}

function reset(): void {
  sent.value = false
  email.value = ''
  consent.value = false
  errorText.value = null
  statusText.value = ''
}
</script>

<template>
  <div class="subscribe-form" :class="{ compact }">
    <div v-if="sent" class="subscribe-done" aria-live="polite">
      <strong>{{ t('subscribe.successTitle') }}</strong>
      <p>{{ t('subscribe.successBody') }}</p>
      <p class="subscribe-note">{{ t('subscribe.noEnumeration') }}</p>
      <button type="button" class="btn btn-ghost btn-sm" @click="reset">
        {{ t('subscribe.again') }}
      </button>
    </div>

    <form v-else novalidate @submit.prevent="onSubmit">
      <div class="subscribe-row">
        <label class="subscribe-email">
          <span class="filter-label">{{ t('subscribe.email') }}</span>
          <input
            :id="uid"
            v-model="email"
            class="input"
            type="email"
            autocomplete="email"
            inputmode="email"
            maxlength="320"
            :placeholder="t('subscribe.emailPlaceholder')"
            :disabled="submitting"
            :aria-invalid="errorText ? 'true' : 'false'"
            :aria-describedby="describedBy"
          />
        </label>
        <button class="btn btn-primary subscribe-submit" type="submit" :disabled="submitting">
          {{ submitting ? t('subscribe.submitting') : t('subscribe.submit') }}
        </button>
      </div>

      <p :id="`${uid}-hint`" class="subscribe-hint">{{ t('subscribe.privacy') }}</p>

      <label class="subscribe-consent">
        <input v-model="consent" type="checkbox" :disabled="submitting" :aria-describedby="describedBy" />
        <span>{{ t('subscribe.consent') }}</span>
      </label>

      <p v-if="errorText" :id="`${uid}-error`" class="subscribe-error" role="alert">
        {{ errorText }}
      </p>
      <p class="subscribe-live" aria-live="polite">{{ statusText }}</p>
    </form>
  </div>
</template>

<style scoped>
.subscribe-form {
  display: grid;
  gap: 8px;
}

.subscribe-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: flex-end;
}

.subscribe-email {
  display: grid;
  gap: 5px;
  flex: 1 1 240px;
  min-width: 0;
}

.filter-label {
  color: var(--muted);
  font-size: 11px;
}

.subscribe-email .input {
  width: 100%;
}

.subscribe-submit {
  white-space: nowrap;
}

.subscribe-hint {
  margin: 0;
  color: var(--muted-dim);
  font-size: 11px;
}

.subscribe-consent {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
  cursor: pointer;
}

.subscribe-consent input {
  margin-top: 2px;
  accent-color: var(--accent);
}

.subscribe-error {
  margin: 0;
  color: var(--error);
  font-size: 12px;
}

.subscribe-live {
  margin: 0;
  min-height: 0;
  font-size: 12px;
  color: var(--success);
}

.subscribe-done {
  display: grid;
  gap: 8px;
  padding: 14px 16px;
  border: 1px solid color-mix(in srgb, var(--success) 40%, var(--border));
  border-radius: var(--radius);
  background: color-mix(in srgb, var(--success) 8%, transparent);
}

.subscribe-done strong {
  font-size: 14px;
}

.subscribe-done p {
  margin: 0;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.6;
}

.subscribe-note {
  color: var(--muted-dim) !important;
  font-size: 11.5px !important;
}

.compact {
  gap: 4px;
}
</style>
