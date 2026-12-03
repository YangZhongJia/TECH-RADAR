<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { api } from '@/api/client'
import { t } from '@/utils/i18n'

/**
 * The site-wide vote. Four things happen on a click, all on the compositor:
 * the heart scales, the number rolls, a few particles leave the icon, and a
 * short halo fades. Nothing animates layout, so the nav bar cannot shift.
 *
 * The count comes from the server on every response; the client only shows an
 * optimistic bump while the request is in flight and rolls it back on failure.
 */

const total = ref<number | null>(null)
const liked = ref(false)
const pending = ref(false)
const failed = ref(false)

// Animation is driven by a token that increments per click, so a CSS animation
// restarts by changing `key` rather than by forcing reflows.
const burst = ref(0)
const heartKey = ref(0)
const prevTotal = ref<number | null>(null)
const nextTotal = ref<number | null>(null)
const rolling = ref(false)

const PARTICLES = 6
const particles = ref<{ id: number; dx: number; dy: number }[]>([])

let particleSeq = 0
let rollTimer: ReturnType<typeof setTimeout> | null = null

function spawnParticles() {
  const made: { id: number; dx: number; dy: number }[] = []
  for (let i = 0; i < PARTICLES; i += 1) {
    // Even spread around the circle, with a short radius so the burst stays
    // inside the button and cannot grow the clickable area.
    const angle = (Math.PI * 2 * i) / PARTICLES - Math.PI / 2
    const radius = 11 + (i % 3) * 3
    made.push({
      id: (particleSeq += 1),
      dx: Math.cos(angle) * radius,
      dy: Math.sin(angle) * radius,
    })
  }
  particles.value = made
  // Clearing the array removes the nodes; the animation is not left running.
  setTimeout(() => {
    particles.value = []
  }, 520)
}

function rollTo(value: number) {
  if (total.value === value) return
  prevTotal.value = total.value
  nextTotal.value = value
  rolling.value = true
  if (rollTimer) clearTimeout(rollTimer)
  rollTimer = setTimeout(() => {
    total.value = value
    rolling.value = false
    prevTotal.value = null
    nextTotal.value = null
  }, 420)
}

async function vote() {
  if (pending.value || liked.value) return
  pending.value = true
  failed.value = false

  // Optimistic: the animation must start on the click, not on the response.
  const before = total.value ?? 0
  burst.value += 1
  heartKey.value += 1
  liked.value = true
  rollTo(before + 1)
  spawnParticles()

  try {
    const res = (await api.like()).data
    total.value = res.total
    liked.value = res.liked
    rolling.value = false
    prevTotal.value = null
    nextTotal.value = null
  } catch {
    // Put everything back: a vote that was not counted must not look counted.
    liked.value = false
    total.value = before
    rolling.value = false
    prevTotal.value = null
    nextTotal.value = null
    failed.value = true
    setTimeout(() => {
      failed.value = false
    }, 3200)
  } finally {
    pending.value = false
  }
}

onMounted(async () => {
  try {
    const res = (await api.likes()).data
    total.value = res.total
    liked.value = res.liked
  } catch {
    // A silent failure here leaves the button at "—"; clicking still works.
    total.value = null
  }
})

onBeforeUnmount(() => {
  if (rollTimer) clearTimeout(rollTimer)
})
</script>

<template>
  <button
    class="like-btn"
    :class="{ 'is-liked': liked, 'is-pending': pending, 'is-failed': failed }"
    type="button"
    :aria-pressed="liked"
    :aria-label="`${liked ? t('like.likedLabel') : t('like.idleLabel')} · ${total ?? '—'}`"
    :title="failed ? t('like.retry') : liked ? t('like.likedLabel') : t('like.idleLabel')"
    @click="vote"
  >
    <span class="like-icon" :key="heartKey" :class="{ 'is-bursting': burst > 0 }">
      <svg v-if="liked" width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
        <path d="M12 20.5s-7.6-4.6-9.2-9.1A5 5 0 0 1 12 6.4a5 5 0 0 1 9.2 5c-1.6 4.5-9.2 9.1-9.2 9.1Z" />
      </svg>
      <svg v-else width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
        <path d="M12 20.5s-7.6-4.6-9.2-9.1A5 5 0 0 1 12 6.4a5 5 0 0 1 9.2 5c-1.6 4.5-9.2 9.1-9.2 9.1Z" stroke-linecap="round" stroke-linejoin="round" />
      </svg>
      <span class="like-halo" aria-hidden="true"></span>
      <span
        v-for="p in particles"
        :key="p.id"
        class="like-particle"
        :style="{ '--dx': `${p.dx}px`, '--dy': `${p.dy}px` }"
        aria-hidden="true"
      ></span>
    </span>

    <span class="like-count" :class="{ 'is-rolling': rolling }">
      <span class="count-old" aria-hidden="true">{{ prevTotal ?? total ?? '—' }}</span>
      <span class="count-new" aria-hidden="true">{{ nextTotal ?? total ?? '—' }}</span>
    </span>

    <span class="like-label">
      <!-- Both labels occupy one grid cell so the pill is as wide as the longer
           one. A min-width would need a magic number per locale. -->
      <span :class="{ 'is-hidden': liked }">{{ t('like.support') }}</span>
      <span :class="{ 'is-hidden': !liked }">{{ t('like.liked') }}</span>
    </span>
  </button>
</template>

<style scoped>
.like-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 10px 0 8px;
  border-radius: 999px;
  border: 1px solid color-mix(in srgb, var(--accent) 18%, var(--border));
  background: color-mix(in srgb, var(--accent) 5%, transparent);
  color: var(--muted);
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
  cursor: pointer;
  transition:
    background 180ms ease,
    border-color 180ms ease,
    color 180ms ease;
}

.like-btn:hover {
  background: linear-gradient(180deg, color-mix(in srgb, var(--accent) 14%, transparent), color-mix(in srgb, var(--accent) 6%, transparent));
  border-color: color-mix(in srgb, var(--accent) 42%, var(--border));
  color: var(--fg);
}

.like-btn.is-liked {
  color: var(--accent);
  border-color: color-mix(in srgb, var(--accent) 45%, var(--border));
  background: color-mix(in srgb, var(--accent) 10%, transparent);
  box-shadow: 0 0 12px rgba(59, 130, 246, 0.16);
}

.like-btn.is-pending {
  cursor: progress;
}

.like-btn.is-failed {
  border-color: color-mix(in srgb, var(--error) 45%, var(--border));
}

.like-icon {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 15px;
  height: 15px;
  flex: none;
}

/* 1.35 → 0.92 → 1 over 450ms: a bounce that settles, not a wobble. */
.like-icon.is-bursting {
  animation: heart-bounce 450ms cubic-bezier(0.34, 1.56, 0.64, 1);
}

@keyframes heart-bounce {
  0% {
    transform: scale(1);
  }
  38% {
    transform: scale(1.35);
  }
  68% {
    transform: scale(0.92);
  }
  100% {
    transform: scale(1);
  }
}

.like-halo {
  position: absolute;
  inset: -7px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(59, 130, 246, 0.25), rgba(96, 165, 250, 0) 70%);
  opacity: 0;
  pointer-events: none;
}

.like-btn.is-liked .like-halo {
  animation: halo-fade 500ms ease-out;
}

@keyframes halo-fade {
  0% {
    opacity: 0;
    transform: scale(0.7);
  }
  35% {
    opacity: 1;
  }
  100% {
    opacity: 0;
    transform: scale(1.5);
  }
}

/* 3. Small dots leaving the icon; they fade before reaching the edge. */
.like-particle {
  position: absolute;
  top: 50%;
  left: 50%;
  width: 3px;
  height: 3px;
  margin: -1.5px 0 0 -1.5px;
  border-radius: 50%;
  background: var(--accent);
  opacity: 0;
  pointer-events: none;
  animation: particle-out 450ms ease-out forwards;
}

@keyframes particle-out {
  0% {
    opacity: 1;
    transform: translate(0, 0) scale(1);
  }
  100% {
    opacity: 0;
    transform: translate(var(--dx), var(--dy)) scale(0.4);
  }
}

/* 2. Rolling number: old value slides up, new one rises into place. */
.like-count {
  position: relative;
  display: inline-block;
  min-width: 2ch;
  height: 1.15em;
  overflow: hidden;
  line-height: 1.15em;
  text-align: left;
}

.count-old,
.count-new {
  display: block;
  transition:
    transform 400ms cubic-bezier(0.22, 0.61, 0.36, 1),
    opacity 400ms ease;
}

.count-new {
  position: absolute;
  inset: 0;
  transform: translateY(110%);
  opacity: 0;
}

.like-count.is-rolling .count-old {
  transform: translateY(-110%);
  opacity: 0;
}

.like-count.is-rolling .count-new {
  transform: translateY(0);
  opacity: 1;
}

.like-label {
  display: grid;
  color: inherit;
  opacity: 0.78;
  white-space: nowrap;
  text-align: left;
}

/* Both labels sit in the same cell, so the cell is as wide as the wider one. */
.like-label > span {
  grid-area: 1 / 1;
}

.like-label > .is-hidden {
  visibility: hidden;
}

/* Motion is decoration here; the state change is the content. */
@media (prefers-reduced-motion: reduce) {
  .like-icon.is-bursting,
  .like-particle,
  .like-btn.is-liked .like-halo {
    animation: none;
  }
  .count-old,
  .count-new {
    transition: none;
  }
  .like-particle {
    display: none;
  }
}

@media (max-width: 720px) {
  .like-label {
    display: none;
  }
  .like-btn {
    padding: 0 8px;
  }
}
</style>
