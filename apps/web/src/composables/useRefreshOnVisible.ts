import { onUnmounted, ref } from 'vue'

/**
 * Re-run `reload` when the tab becomes visible again.
 *
 * A tab left open overnight keeps whatever the API returned when it was opened;
 * coming back to it would otherwise show stale counts. The API sends
 * `Cache-Control: no-store`, so a refetch is the only way to catch up.
 * Requests are skipped when the page was hidden for less than `minIdleMs` so a
 * quick alt-tab does not hammer the API.
 */
export function useRefreshOnVisible(reload: () => unknown, minIdleMs = 30_000): void {
  const hiddenAt = ref<number | null>(null)

  function onVisibilityChange() {
    if (document.visibilityState === 'hidden') {
      hiddenAt.value = Date.now()
      return
    }
    const idle = hiddenAt.value === null ? Infinity : Date.now() - hiddenAt.value
    hiddenAt.value = null
    if (idle >= minIdleMs) void reload()
  }

  document.addEventListener('visibilitychange', onVisibilityChange)
  onUnmounted(() => document.removeEventListener('visibilitychange', onVisibilityChange))
}
