<script setup lang="ts">
/**
 * Back-to-top rocket.
 *
 * Appears once the reader is a page down, then flies to the top on click: the
 * rocket accelerates upward and the page scrolls with the same easing, so the
 * motion reads as one gesture instead of a jump plus a decoration.
 */
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { t } from '@/utils/i18n'

const visible = ref(false)
const launching = ref(false)

// One viewport of scrolling is the threshold: below that the reader has not
// lost their place yet, and a floating button would just cover content.
function syncVisibility() {
  visible.value = window.scrollY > window.innerHeight
}

function scrollToTop() {
  if (launching.value) return
  launching.value = true
  const startY = window.scrollY
  const duration = 620
  const started = performance.now()

  const step = (now: number) => {
    const progress = Math.min(1, (now - started) / duration)
    // Ease-out cubic: fast off the ground, gentle as it docks.
    const eased = 1 - Math.pow(1 - progress, 3)
    window.scrollTo(0, Math.round(startY * (1 - eased)))
    if (progress < 1) {
      requestAnimationFrame(step)
    } else {
      // Let the exhaust finish before the button drops back into its idle pose.
      window.setTimeout(() => {
        launching.value = false
      }, 260)
    }
  }
  requestAnimationFrame(step)
}

onMounted(() => {
  syncVisibility()
  window.addEventListener('scroll', syncVisibility, { passive: true })
})

onBeforeUnmount(() => {
  window.removeEventListener('scroll', syncVisibility)
})
</script>

<template>
  <Transition name="rocket">
    <button
      v-if="visible"
      class="rocket-btn"
      :class="{ launching }"
      type="button"
      :aria-label="t('common.backToTop')"
      :title="t('common.backToTop')"
      @click="scrollToTop"
    >
      <span class="rocket-trail" aria-hidden="true">
        <i></i><i></i><i></i>
      </span>
      <svg class="rocket-art" viewBox="0 0 24 24" aria-hidden="true">
        <!-- Body: nose cone, hull, and fins, drawn to read at 22px. -->
        <path
          d="M12 2.6c2.1 1.7 3.3 4.2 3.3 7.1v4.2l1.9 2.3c.3.4.4.9.4 1.4v2.1l-3.4-1.6-2.2 2.4-2.2-2.4-3.4 1.6v-2.1c0-.5.1-1 .4-1.4l1.9-2.3V9.7c0-2.9 1.2-5.4 3.3-7.1Z"
          fill="currentColor"
        />
        <circle cx="12" cy="9.3" r="1.55" fill="var(--rocket-window)" />
      </svg>
    </button>
  </Transition>
</template>

<style scoped>
.rocket-btn {
  position: fixed;
  right: 22px;
  bottom: 22px;
  z-index: 60;
  width: 46px;
  height: 46px;
  display: grid;
  place-items: center;
  padding: 0;
  border: 1px solid color-mix(in srgb, var(--accent) 45%, transparent);
  border-radius: 50%;
  background: radial-gradient(circle at 50% 30%, color-mix(in srgb, var(--accent) 88%, #fff), var(--accent));
  color: var(--accent-fg);
  cursor: pointer;
  box-shadow: 0 10px 26px -8px color-mix(in srgb, var(--accent) 70%, transparent);
  transition: transform 220ms cubic-bezier(0.22, 1, 0.36, 1), box-shadow 220ms ease;
  --rocket-window: rgba(255, 255, 255, 0.92);
}

.rocket-btn:hover {
  transform: translateY(-3px) scale(1.04);
  box-shadow: 0 16px 32px -8px color-mix(in srgb, var(--accent) 80%, transparent);
}

.rocket-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 3px;
}

.rocket-btn:active {
  transform: translateY(0) scale(0.97);
}

.rocket-art {
  width: 22px;
  height: 22px;
  /* Idle: a gentle bob so the control reads as alive without demanding attention. */
  animation: rocket-idle 3.2s ease-in-out infinite;
}

/* Exhaust: three puffs that only appear during launch. */
.rocket-trail {
  position: absolute;
  bottom: -2px;
  left: 50%;
  width: 10px;
  height: 10px;
  transform: translateX(-50%);
  pointer-events: none;
  opacity: 0;
}

.rocket-trail i {
  position: absolute;
  left: 50%;
  bottom: 0;
  width: 6px;
  height: 6px;
  margin-left: -3px;
  border-radius: 50%;
  background: color-mix(in srgb, var(--accent) 55%, #fff);
  opacity: 0;
}

.rocket-btn.launching .rocket-art {
  animation: rocket-launch 620ms cubic-bezier(0.4, 0, 0.2, 1) forwards;
}

.rocket-btn.launching .rocket-trail {
  opacity: 1;
}

.rocket-btn.launching .rocket-trail i {
  animation: puff 620ms ease-out forwards;
}

.rocket-btn.launching .rocket-trail i:nth-child(2) {
  animation-delay: 90ms;
}

.rocket-btn.launching .rocket-trail i:nth-child(3) {
  animation-delay: 180ms;
}

@keyframes rocket-idle {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-2px); }
}

@keyframes rocket-launch {
  0% { transform: translateY(0) rotate(0deg); }
  35% { transform: translateY(-14px) rotate(-4deg); }
  70% { transform: translateY(-30px) rotate(2deg); opacity: 0.85; }
  100% { transform: translateY(-46px) rotate(0deg); opacity: 0; }
}

@keyframes puff {
  0% { opacity: 0.9; transform: translateY(0) scale(0.6); }
  100% { opacity: 0; transform: translateY(18px) scale(1.5); }
}

/* Entrance/exit: rise into place, drop out of the way. */
.rocket-enter-active,
.rocket-leave-active {
  transition: opacity 200ms ease, transform 220ms cubic-bezier(0.22, 1, 0.36, 1);
}

.rocket-enter-from,
.rocket-leave-to {
  opacity: 0;
  transform: translateY(12px) scale(0.9);
}

@media (prefers-reduced-motion: reduce) {
  .rocket-art,
  .rocket-btn.launching .rocket-art,
  .rocket-btn.launching .rocket-trail i {
    animation: none;
  }
  .rocket-enter-active,
  .rocket-leave-active {
    transition: opacity 150ms ease;
  }
}
</style>
