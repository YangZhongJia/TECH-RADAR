<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { t } from '@/utils/i18n'

const BASE = '/api/v1'
const REPO_PATTERN = /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/?$/

type RepoProblem = 'required' | 'invalid'
type ErrorKey = 'submit.errorFallback' | 'submit.networkError'

const repoUrl = ref('')
const reason = ref('')
const submitting = ref(false)
const submitted = ref(false)
const repoProblem = ref<RepoProblem | null>(null)
const errorText = ref<string | null>(null)
const errorKey = ref<ErrorKey | null>(null)
const httpStatus = ref<number | null>(null)
const repoInput = ref<HTMLInputElement | null>(null)

const repoErrorMessage = computed(() => {
  if (repoProblem.value === 'required') return t('submit.repoRequired')
  if (repoProblem.value === 'invalid') return t('submit.repoInvalid')
  return ''
})

const submitErrorMessage = computed(() => {
  if (errorText.value) return errorText.value
  if (!errorKey.value) return ''
  return httpStatus.value ? `${t(errorKey.value)} (HTTP ${httpStatus.value})` : t(errorKey.value)
})

function validateRepo(value: string): RepoProblem | null {
  const trimmed = value.trim()
  if (!trimmed) return 'required'
  if (!REPO_PATTERN.test(trimmed)) return 'invalid'
  return null
}

function resetErrors() {
  errorText.value = null
  errorKey.value = null
  httpStatus.value = null
}

function onRepoInput() {
  resetErrors()
  if (repoProblem.value) repoProblem.value = validateRepo(repoUrl.value)
}

function onRepoBlur() {
  repoProblem.value = validateRepo(repoUrl.value)
}

function resetForm() {
  submitted.value = false
  repoUrl.value = ''
  reason.value = ''
  repoProblem.value = null
  resetErrors()
  nextTick(() => repoInput.value?.focus())
}

async function onSubmit() {
  if (submitting.value) return
  resetErrors()
  repoProblem.value = validateRepo(repoUrl.value)
  if (repoProblem.value) {
    repoInput.value?.focus()
    return
  }

  submitting.value = true
  try {
    const response = await fetch(`${BASE}/submissions`, {
      method: 'POST',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify({ repo_url: repoUrl.value.trim(), reason: reason.value.trim() }),
    })

    let payload: unknown = null
    try {
      payload = await response.json()
    } catch {
      payload = null
    }

    if (!response.ok) {
      const message = (payload as { error?: { message?: string } } | null)?.error?.message
      if (message) errorText.value = message
      else {
        errorKey.value = 'submit.errorFallback'
        httpStatus.value = response.status
      }
      return
    }

    submitted.value = true
    repoUrl.value = ''
    reason.value = ''
    repoProblem.value = null
  } catch {
    errorKey.value = 'submit.networkError'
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
          <h1 class="page-title">{{ t('submit.title') }}</h1>
          <p class="page-sub">{{ t('submit.subtitle') }}</p>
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
          <strong class="success-title">{{ t('submit.successTitle') }}</strong>
          <p class="success-body">{{ t('submit.successBody') }}</p>
          <button type="button" class="btn btn-ghost" @click="resetForm">{{ t('submit.again') }}</button>
        </div>
      </section>

      <section v-else class="panel">
        <form class="panel-body submit-form" novalidate @submit.prevent="onSubmit">
          <div class="field">
            <label class="field-label" for="repo-url">
              <span>{{ t('submit.repoLabel') }}</span>
              <span class="field-req" aria-hidden="true">*</span>
            </label>
            <input
              id="repo-url"
              ref="repoInput"
              v-model="repoUrl"
              class="input"
              type="url"
              autocomplete="off"
              spellcheck="false"
              :placeholder="t('submit.repoPlaceholder')"
              :disabled="submitting"
              :aria-invalid="repoProblem ? 'true' : 'false'"
              aria-describedby="repo-hint repo-error"
              @input="onRepoInput"
              @blur="onRepoBlur"
            />
            <p id="repo-hint" class="field-hint">{{ t('submit.repoHint') }}</p>
            <p v-if="repoProblem" id="repo-error" class="field-error" role="alert">{{ repoErrorMessage }}</p>
          </div>

          <div class="field">
            <label class="field-label" for="repo-reason">{{ t('submit.reasonLabel') }}</label>
            <textarea
              id="repo-reason"
              v-model="reason"
              class="input field-textarea"
              rows="5"
              :placeholder="t('submit.reasonPlaceholder')"
              :disabled="submitting"
            ></textarea>
          </div>

          <p v-if="submitErrorMessage" class="form-error" role="alert">{{ submitErrorMessage }}</p>

          <div class="submit-actions">
            <button type="submit" class="btn btn-primary submit-btn" :disabled="submitting">
              {{ submitting ? t('submit.submitting') : t('submit.submit') }}
            </button>
          </div>
        </form>
      </section>
    </div>
  </div>
</template>

<style scoped>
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

.form-error {
  padding: 9px 11px;
  border: 1px solid color-mix(in srgb, var(--error) 42%, transparent);
  border-radius: var(--radius-sm);
  background: color-mix(in srgb, var(--error) 8%, transparent);
  color: var(--error);
  font-size: 13px;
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
</style>
