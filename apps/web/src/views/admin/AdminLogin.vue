<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { adminApi, ApiError, setCsrfToken } from '@/api/client'
import { t } from '@/utils/i18n'

const route = useRoute()
const router = useRouter()

const username = ref('')
const password = ref('')
const loading = ref(false)
const error = ref<string | null>(null)

function targetPath(): string {
  const value = route.query.redirect
  const path = typeof value === 'string' ? value : ''
  return path.startsWith('/admin') ? path : '/admin'
}

async function submit() {
  if (loading.value) return
  error.value = null
  if (!username.value.trim() || !password.value) {
    error.value = t('admin.loginMissing')
    return
  }
  loading.value = true
  try {
    const res = await adminApi.login(username.value.trim(), password.value)
    setCsrfToken(res.data.csrf_token)
    await router.replace(targetPath())
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : t('admin.loginFailed')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="admin-login">
    <div class="panel login-card">
      <div class="login-brand">
        <span class="brand-mark" aria-hidden="true">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
            <circle cx="12" cy="12" r="9" stroke-opacity=".5" />
            <circle cx="12" cy="12" r="4" />
            <path d="M12 12l7-5" stroke-linecap="round" />
          </svg>
        </span>
        <div>
          <strong>TECH RADAR</strong>
          <span>{{ t('admin.loginTitle') }}</span>
        </div>
      </div>

      <p class="login-note">{{ t('admin.loginNote') }}</p>

      <form class="login-form" @submit.prevent="submit">
        <label class="field">
          <span>{{ t('admin.username') }}</span>
          <input
            v-model="username"
            class="input"
            type="text"
            name="username"
            autocomplete="username"
            :placeholder="t('admin.usernamePlaceholder')"
            :disabled="loading"
          />
        </label>
        <label class="field">
          <span>{{ t('admin.password') }}</span>
          <input
            v-model="password"
            class="input"
            type="password"
            name="password"
            autocomplete="current-password"
            :placeholder="t('admin.passwordPlaceholder')"
            :disabled="loading"
          />
        </label>

        <p v-if="error" class="login-error" role="alert">{{ error }}</p>

        <button class="btn btn-primary login-submit" type="submit" :disabled="loading">
          {{ loading ? t('admin.loggingIn') : t('admin.login') }}
        </button>
      </form>

      <p class="login-foot">{{ t('admin.loginFoot') }}</p>
    </div>
  </div>
</template>

<style scoped>
.admin-login {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 32px 20px;
  background: var(--bg-deep);
}

.login-card {
  width: min(390px, 100%);
  padding: 26px 26px 22px;
}

.login-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.login-brand .brand-mark {
  width: 40px;
  height: 40px;
}

.login-brand strong {
  display: block;
  font-size: 13px;
  letter-spacing: 0.16em;
}

.login-brand span {
  display: block;
  margin-top: 2px;
  color: var(--muted);
  font-size: 11.5px;
  letter-spacing: 0.08em;
}

.login-note {
  margin-top: 18px;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.7;
}

.login-form {
  display: grid;
  gap: 14px;
  margin-top: 20px;
}

.field {
  display: grid;
  gap: 6px;
}

.field span {
  color: var(--muted);
  font-size: 12px;
}

.field .input {
  width: 100%;
}

.login-error {
  color: var(--error);
  font-size: 12.5px;
}

.login-submit {
  width: 100%;
  justify-content: center;
  margin-top: 4px;
}

.login-submit:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.login-foot {
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
  color: var(--muted-dim);
  font-size: 11px;
  line-height: 1.65;
}
</style>
