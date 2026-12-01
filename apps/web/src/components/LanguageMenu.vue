<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { localeName, localeSignal, locales, setLocale, t, type LocaleCode } from '@/utils/i18n'

const open = ref(false)
const root = ref<HTMLElement | null>(null)
const trigger = ref<HTMLButtonElement | null>(null)

const currentName = computed(() => localeName(localeSignal.value))

function toggle() {
  open.value = !open.value
}

function close(refocus = false) {
  if (!open.value) return
  open.value = false
  if (refocus) trigger.value?.focus()
}

function choose(code: LocaleCode) {
  setLocale(code)
  close(true)
}

function onPointerDown(event: PointerEvent) {
  if (!open.value) return
  const target = event.target as Node | null
  if (root.value && target && !root.value.contains(target)) open.value = false
}

function onKeydown(event: KeyboardEvent) {
  if (event.key !== 'Escape' || !open.value) return
  event.stopPropagation()
  close(true)
}

onMounted(() => {
  document.addEventListener('pointerdown', onPointerDown)
  document.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onPointerDown)
  document.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <div ref="root" class="lang-menu">
    <button
      ref="trigger"
      type="button"
      class="lang-trigger"
      aria-haspopup="menu"
      :aria-expanded="open"
      :aria-label="t('lang.menu')"
      :title="t('lang.menu')"
      @click="toggle"
    >
      <svg class="lang-globe" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
        <circle cx="12" cy="12" r="8.5" />
        <path d="M3.6 12h16.8M12 3.5c2.4 2.4 3.6 5.3 3.6 8.5s-1.2 6.1-3.6 8.5c-2.4-2.4-3.6-5.3-3.6-8.5S9.6 5.9 12 3.5Z" />
      </svg>
      <span class="lang-name">{{ currentName }}</span>
      <svg class="lang-caret" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <path d="m6 9 6 6 6-6" />
      </svg>
    </button>

    <ul v-if="open" class="lang-list" role="menu" :aria-label="t('lang.label')">
      <li v-for="option in locales" :key="option.code">
        <button
          type="button"
          role="menuitemradio"
          class="lang-option"
          :class="{ 'is-active': option.code === localeSignal }"
          :aria-checked="option.code === localeSignal"
          @click="choose(option.code)"
        >
          <span>{{ option.name }}</span>
          <svg
            v-if="option.code === localeSignal"
            class="lang-check"
            viewBox="0 0 24 24"
            width="14"
            height="14"
            fill="none"
            stroke="currentColor"
            stroke-width="2.2"
            aria-hidden="true"
          >
            <path d="m5 12.5 4.5 4.5L19 7" />
          </svg>
        </button>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.lang-menu {
  position: relative;
  display: inline-flex;
}

.lang-trigger {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 10px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: var(--surface);
  color: var(--fg);
  font-size: 12.5px;
  line-height: 1;
  cursor: pointer;
  transition: border-color 0.16s ease, color 0.16s ease;
}

.lang-trigger:hover {
  border-color: var(--border-strong);
}

.lang-trigger[aria-expanded='true'] {
  border-color: var(--accent);
}

.lang-globe,
.lang-caret {
  color: var(--muted);
  flex: none;
}

.lang-trigger[aria-expanded='true'] .lang-caret {
  transform: rotate(180deg);
}

.lang-name {
  white-space: nowrap;
}

.lang-list {
  position: absolute;
  top: calc(100% + 6px);
  right: 0;
  z-index: 60;
  min-width: 176px;
  margin: 0;
  padding: 5px;
  list-style: none;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
}

.lang-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  padding: 7px 9px;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--fg);
  font-size: 12.5px;
  text-align: left;
  cursor: pointer;
}

.lang-option:hover,
.lang-option:focus-visible {
  background: var(--surface-2);
}

.lang-option.is-active {
  color: var(--accent);
  font-weight: 600;
}

.lang-check {
  flex: none;
  color: var(--accent);
}
</style>
