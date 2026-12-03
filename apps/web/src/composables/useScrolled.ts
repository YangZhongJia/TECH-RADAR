import { onBeforeUnmount, onMounted, ref } from 'vue'

/**
 * True once the page has scrolled past `threshold` pixels.
 *
 * Used to fade the top bar from transparent to frosted glass. The value is
 * updated on rAF, never per scroll event, so a long drag does not cause a
 * layout thrash; `passive` keeps the listener off the critical path.
 */
export function useScrolled(threshold = 24) {
  const scrolled = ref(false)
  let ticking = false

  function read() {
    ticking = false
    scrolled.value = window.scrollY > threshold
  }

  function onScroll() {
    if (ticking) return
    ticking = true
    requestAnimationFrame(read)
  }

  onMounted(() => {
    read()
    window.addEventListener('scroll', onScroll, { passive: true })
  })

  onBeforeUnmount(() => window.removeEventListener('scroll', onScroll))

  return scrolled
}
