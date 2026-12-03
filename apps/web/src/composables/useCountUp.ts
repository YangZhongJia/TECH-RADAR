import { onBeforeUnmount, onMounted, ref } from 'vue'

/**
 * Count from 0 to `target` once, when the element first scrolls into view.
 *
 * Runs at most once per mount: an operator scrolling up and down all day must
 * not see the numbers rewind. `prefers-reduced-motion` jumps straight to the
 * final value, because a counting animation is exactly the motion that setting
 * asks to skip.
 */
export function useCountUp(target: () => number, durationMs = 1100) {
  const el = ref<HTMLElement | null>(null)
  const value = ref(0)
  let done = false
  let frame = 0
  let observer: IntersectionObserver | null = null

  function settle() {
    done = true
    value.value = target()
    observer?.disconnect()
    observer = null
  }

  function run() {
    const goal = target()
    if (!Number.isFinite(goal) || goal <= 0) {
      value.value = goal || 0
      return
    }
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      settle()
      return
    }
    const start = performance.now()
    const step = (now: number) => {
      const t = Math.min(1, (now - start) / durationMs)
      // Ease-out cubic: fast at first, settles gently on the real number.
      const eased = 1 - Math.pow(1 - t, 3)
      value.value = Math.round(goal * eased)
      if (t < 1) frame = requestAnimationFrame(step)
      else settle()
    }
    frame = requestAnimationFrame(step)
  }

  onMounted(() => {
    if (!el.value) return
    observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting && !done) {
            run()
            observer?.disconnect()
            observer = null
          }
        }
      },
      { threshold: 0.25 },
    )
    observer.observe(el.value)
  })

  onBeforeUnmount(() => {
    cancelAnimationFrame(frame)
    observer?.disconnect()
  })

  return { el, value }
}
