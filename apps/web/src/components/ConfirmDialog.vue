<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { t } from '@/utils/i18n'

/**
 * An in-page confirmation, because `window.confirm` is not reliable.
 *
 * Browser dialogs are silently suppressed by popup blockers, extensions and
 * some embedded webviews: the call returns false and the action simply never
 * happens, with no error the user can see. That is exactly what made the
 * "build report" button look broken — the request was never sent, and nothing
 * on the page said why. A rendered dialog cannot be suppressed.
 */
const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    body?: string
    confirmLabel?: string
    cancelLabel?: string
    busy?: boolean
    danger?: boolean
  }>(),
  { body: '', confirmLabel: '', cancelLabel: '', busy: false, danger: false },
)

const emit = defineEmits<{ confirm: []; cancel: [] }>()

const panel = ref<HTMLElement | null>(null)

function onKey(event: KeyboardEvent) {
  if (!props.open) return
  if (event.key === 'Escape') {
    event.preventDefault()
    emit('cancel')
  } else if (event.key === 'Enter') {
    event.preventDefault()
    if (!props.busy) emit('confirm')
  }
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      window.addEventListener('keydown', onKey)
      // Focus the panel so Enter and Escape reach this handler, not the page.
      requestAnimationFrame(() => panel.value?.focus())
    } else {
      window.removeEventListener('keydown', onKey)
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <div
    v-if="open"
    class="overlay confirm-overlay"
    role="dialog"
    aria-modal="true"
    :aria-label="title"
    @click.self="!busy && emit('cancel')"
  >
    <div ref="panel" class="dialog confirm-dialog" tabindex="-1">
      <div class="confirm-head">
        <h3 class="confirm-title">{{ title }}</h3>
      </div>
      <p v-if="body" class="confirm-body">{{ body }}</p>
      <div class="confirm-actions">
        <button type="button" class="btn btn-ghost btn-sm" :disabled="busy" @click="emit('cancel')">
          {{ cancelLabel || t('common.cancel') }}
        </button>
        <button
          type="button"
          class="btn btn-sm"
          :class="danger ? 'btn-danger' : 'btn-primary'"
          :disabled="busy"
          @click="emit('confirm')"
        >
          {{ busy ? t('common.working') : confirmLabel || t('common.confirm') }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* Sits above the search dialog's layer; this is a blocking decision. */
.confirm-overlay {
  z-index: 120;
  place-items: center;
  padding: 16px;
}

.confirm-dialog {
  width: min(420px, 100%);
  padding: 20px;
  outline: none;
}

.confirm-head {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.confirm-title {
  margin: 0;
  font-size: 15px;
  font-weight: 620;
  line-height: 1.4;
}

.confirm-body {
  margin: 10px 0 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}

.confirm-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 20px;
}
</style>
