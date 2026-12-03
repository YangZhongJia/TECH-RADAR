<script setup lang="ts">
/**
 * A message to the operators, separate from suggesting a repository.
 *
 * `page_path` is captured at mount rather than at submit: the reader may have
 * navigated in another tab, but the complaint is about the page they were
 * looking at when they decided to write.
 */
import { computed, nextTick, ref } from 'vue'
import { useRoute } from 'vue-router'
import { t } from '@/utils/i18n'

const BASE = '/api/v1'
const route = useRoute()

type Category = 'correction' | 'suggestion' | 'bug' | 'other'

const CATEGORIES: { key: Category; labelKey: string }[] = [
  { key: 'correction', labelKey: 'feedback.catCorrection' },
  { key: 'suggestion', labelKey: 'feedback.catSuggestion' },
  { key: 'bug', labelKey: 'feedback.catBug' },
  { key: 'other', labelKey: 'feedback.catOther' },
]

const category = ref<Category>('correction')
const message = ref('')
const contact = ref('')
const submitting = ref(false)
const submitted = ref(false)
const errorText = ref<string | null>(null)
const messageProblem = ref(false)
const messageInput = ref<HTMLTextAreaElement | null>(null)

// Frozen at mount: the page the reader was on when they opened this form.
const pagePath = route.fullPath

const tooShort = computed(() => message.value.trim().length > 0 && message.value.trim().length < 4)

function reset() {
  submitted.value = false
  message.value = ''
  contact.value = ''
  category.value = 'correction'
  errorText.value = null
  messageProblem.value = false
  nextTick(() => messageInput.value?.focus())
}

async function onSubmit() {
  if (submitting.value) return
  errorText.value = null
  const text = message.value.trim()
  if (text.length < 4) {
    messageProblem.value = true
    messageInput.value?.focus()
    return
  }
  messageProblem.value = false
  submitting.value = true
  try {
    const response = await fetch(`${BASE}/feedback`, {
      method: 'POST',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify({
        category: category.value,
        message: text,
        page_path: pagePath,
        contact: contact.value.trim() || null,
      }),
    })
    let payload: unknown = null
    try {
      payload = await response.json()
    } catch {
      payload = null
    }
    if (!response.ok) {
      const msg = (payload as { error?: { message?: string } } | null)?.error?.message
      errorText.value = msg ?? `${t('submit.errorFallback')} (HTTP ${response.status})`
      return
    }
    submitted.value = true
    message.value = ''
    contact.value = ''
  } catch {
    errorText.value = t('submit.networkError')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="page">
    <div class="submit-wrap">
      <header class="page-head">
        <div>
          <h1 class="page-title">{{ t('feedback.title') }}</h1>
          <p class="page-sub">{{ t('feedback.subtitle') }}</p>
        </div>
      </header>

      <section v-if="submitted" class="panel" aria-live="polite">
        <div class="panel-body submit-success">
          <svg
            class="success-mark"
            viewBox="0 0 24 24"
            width="36"
            height="36"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            aria-hidden="true"
          >
            <circle cx="12" cy="12" r="9" />
            <path d="m8 12.4 2.8 2.8L16.4 9" />
          </svg>
          <strong class="success-title">{{ t('feedback.successTitle') }}</strong>
          <p class="success-body">{{ t('feedback.successBody') }}</p>
          <button type="button" class="btn btn-ghost" @click="reset">{{ t('feedback.again') }}</button>
        </div>
      </section>

      <section v-else class="panel">
        <form class="panel-body submit-form" novalidate @submit.prevent="onSubmit">
          <div class="field">
            <label class="field-label">{{ t('feedback.category') }}</label>
            <div class="cat-row" role="radiogroup" :aria-label="t('feedback.category')">
              <button
                v-for="item in CATEGORIES"
                :key="item.key"
                type="button"
                class="cat-chip"
                :class="{ active: category === item.key }"
                role="radio"
                :aria-checked="category === item.key"
                @click="category = item.key"
              >
                {{ t(item.labelKey) }}
              </button>
            </div>
          </div>

          <div class="field">
            <label class="field-label" for="fb-message">
              <span>{{ t('feedback.message') }}</span>
              <span class="field-req" aria-hidden="true">*</span>
            </label>
            <textarea
              id="fb-message"
              ref="messageInput"
              v-model="message"
              class="input field-textarea"
              rows="6"
              :placeholder="t('feedback.messagePlaceholder')"
              :disabled="submitting"
              :aria-invalid="messageProblem ? 'true' : 'false'"
              aria-describedby="fb-error"
            ></textarea>
            <p v-if="messageProblem" id="fb-error" class="field-error" role="alert">
              {{ t('feedback.tooShort') }}
            </p>
            <p v-else-if="tooShort" class="field-hint">{{ t('feedback.tooShort') }}</p>
          </div>

          <div class="field">
            <label class="field-label" for="fb-contact">{{ t('feedback.contact') }}</label>
            <input
              id="fb-contact"
              v-model="contact"
              class="input"
              type="text"
              autocomplete="email"
              maxlength="200"
              :placeholder="t('feedback.contactPlaceholder')"
              :disabled="submitting"
            />
            <p class="field-hint">{{ t('feedback.contactHint') }}</p>
          </div>

          <p class="page-note">
            <span>{{ t('feedback.page') }}</span>
            <code>{{ pagePath }}</code>
          </p>

          <p v-if="errorText" class="field-error" role="alert">{{ errorText }}</p>

          <div class="submit-actions">
            <button class="btn btn-primary submit-btn" type="submit" :disabled="submitting">
              {{ submitting ? t('feedback.submitting') : t('feedback.submit') }}
            </button>
          </div>
        </form>
      </section>
    </div>
  </div>
</template>

<style scoped>
/* These mirror SubmitView: both pages are the same kind of form, and the
   layout must not drift apart because the styles are scoped per component. */
.submit-wrap {
  max-width: 720px;
  margin: 0 auto;
}

.submit-form {
  display: grid;
  gap: 18px;
  padding: 20px;
}

.field {
  display: grid;
  gap: 6px;
  min-width: 0;
}

.field-label {
  display: flex;
  align-items: baseline;
  gap: 4px;
  font-size: 13px;
  font-weight: 600;
  color: var(--fg);
}

.field-req {
  color: var(--error);
}

.field-textarea {
  min-height: 116px;
  resize: vertical;
  line-height: 1.6;
  font-family: inherit;
}

.field-hint {
  font-size: 12px;
  color: var(--muted-dim);
}

.field-error {
  font-size: 12.5px;
  color: var(--error);
}

.submit-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.submit-btn:disabled {
  opacity: 0.6;
  cursor: progress;
}

.submit-success {
  display: grid;
  justify-items: center;
  gap: 8px;
  padding: 44px 20px;
  text-align: center;
}

.success-mark {
  color: var(--success);
  margin-bottom: 4px;
}

.success-title {
  font-size: 16px;
  font-weight: 620;
}

.success-body {
  color: var(--muted);
  font-size: 13px;
  margin-bottom: 10px;
}

.cat-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.cat-chip {
  padding: 7px 14px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: var(--surface-2);
  color: var(--muted);
  font-size: 13px;
  cursor: pointer;
  transition: border-color 0.16s ease, color 0.16s ease, background-color 0.16s ease;
}

.cat-chip:hover {
  border-color: var(--border-strong);
  color: var(--fg);
}

.cat-chip.active {
  border-color: var(--accent);
  background: var(--accent-soft);
  color: var(--accent);
}

.page-note {
  display: flex;
  align-items: baseline;
  gap: 8px;
  font-size: 12px;
  color: var(--muted-dim);
}

.page-note code {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--muted);
  word-break: break-all;
}

@media (prefers-reduced-motion: reduce) {
  .cat-chip {
    transition: none;
  }
}
</style>
