/**
 * Theme persistence and a tiny reactive signal.
 *
 * The CSS keys on `data-theme`; charts cannot read CSS variables directly, so
 * they subscribe to `themeSignal` and rebuild their option when it flips.
 */
import { ref } from 'vue'

export type Theme = 'dark' | 'light'

const STORAGE_KEY = 'techradar:theme'

export const themeSignal = ref<Theme>('light')

export function readTheme(): Theme {
  // Light is the product default; only an explicit stored 'dark' opts out.
  try {
    return localStorage.getItem(STORAGE_KEY) === 'dark' ? 'dark' : 'light'
  } catch {
    return 'light'
  }
}

export function applyTheme(theme: Theme): void {
  themeSignal.value = theme
  document.documentElement.dataset.theme = theme
  try {
    localStorage.setItem(STORAGE_KEY, theme)
  } catch {
    // Private mode / blocked storage: the theme still applies for this page view.
  }
}

export function initTheme(): void {
  applyTheme(readTheme())
}

export interface ChartPalette {
  tooltipBg: string
  tooltipBorder: string
  text: string
  muted: string
  rule: string
}

/** Chart colors mirror the active theme so tooltips and axes stay legible. */
export function chartPalette(theme: Theme): ChartPalette {
  if (theme === 'light') {
    return {
      tooltipBg: '#ffffff',
      tooltipBorder: '#dbe2ec',
      text: '#0f1a2b',
      muted: '#55637a',
      rule: 'rgba(219, 226, 236, 0.9)',
    }
  }
  return {
    tooltipBg: '#111827',
    tooltipBorder: '#263449',
    text: '#e5edf8',
    muted: '#64748b',
    rule: 'rgba(38, 52, 73, 0.6)',
  }
}
