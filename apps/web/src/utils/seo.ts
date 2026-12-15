/**
 * Per-page document head for the public channel pages.
 *
 * The page components own the copy (it comes from the API), so this composable
 * watches a ref and rewrites the head whenever the data lands. It writes every
 * tag in place instead of re-creating them, so a prerender pass sees the final
 * values and no duplicate canonical/og tags pile up between navigations.
 */
import { onBeforeUnmount, watch, type Ref } from 'vue'
import { useRoute } from 'vue-router'
import { localeSignal } from '@/utils/i18n'

/** og:locale is `ll_TT`; the UI stores BCP-47 tags. */
const LOCALE_OG: Record<string, string> = {
  'zh-CN': 'zh_CN',
  'zh-TW': 'zh_TW',
  en: 'en_US',
  ja: 'ja_JP',
  ru: 'ru_RU',
  vi: 'vi_VN',
}

export interface PageMeta {
  title: string
  description: string
  /** Absolute URL override; defaults to the current path on the public base. */
  canonical?: string
  /** e.g. `noindex,follow` for token pages and filtered lists. */
  robots?: string
  ogType?: string
  ogImage?: string
  jsonLd?: Record<string, unknown> | null
}

/** VITE_PUBLIC_BASE_URL is injected at build time; bare origin only in dev. */
function publicBase(): string {
  const env = import.meta.env as ImportMetaEnv & { VITE_PUBLIC_BASE_URL?: string }
  const configured = (env.VITE_PUBLIC_BASE_URL ?? '').trim().replace(/\/+$/, '')
  if (configured) return configured
  if (import.meta.env.DEV) return window.location.origin
  return ''
}

function ensureMeta(attr: 'name' | 'property', key: string): HTMLMetaElement {
  const selector = `meta[${attr}="${key}"]`
  let el = document.head.querySelector<HTMLMetaElement>(selector)
  if (!el) {
    el = document.createElement('meta')
    el.setAttribute(attr, key)
    document.head.appendChild(el)
  }
  return el
}

function ensureLink(rel: string): HTMLLinkElement {
  let el = document.head.querySelector<HTMLLinkElement>(`link[rel="${rel}"]`)
  if (!el) {
    el = document.createElement('link')
    el.rel = rel
    document.head.appendChild(el)
  }
  return el
}

function jsonLdScript(): HTMLScriptElement {
  let el = document.head.querySelector<HTMLScriptElement>('script#page-jsonld')
  if (!el) {
    el = document.createElement('script')
    el.id = 'page-jsonld'
    el.type = 'application/ld+json'
    document.head.appendChild(el)
  }
  return el
}

function apply(meta: PageMeta, routePath: string): void {
  const base = publicBase()
  const fullTitle = /TECH RADAR/i.test(meta.title) ? meta.title : `${meta.title} · TECH RADAR`
  document.title = fullTitle

  ensureMeta('name', 'description').content = meta.description
  ensureMeta('name', 'robots').content = meta.robots ?? 'index,follow'

  const canonical = meta.canonical ?? `${base}${routePath === '/' ? '' : routePath}`
  ensureLink('canonical').href = canonical

  ensureMeta('property', 'og:site_name').content = 'TECH RADAR'
  ensureMeta('property', 'og:type').content = meta.ogType ?? 'website'
  ensureMeta('property', 'og:title').content = fullTitle
  ensureMeta('property', 'og:description').content = meta.description
  ensureMeta('property', 'og:url').content = canonical
  ensureMeta('property', 'og:image').content = meta.ogImage ?? `${base}/og-default.png`
  ensureMeta('property', 'og:locale').content =
    LOCALE_OG[localeSignal.value] ?? 'zh_CN'

  ensureMeta('name', 'twitter:card').content = 'summary_large_image'
  ensureMeta('name', 'twitter:title').content = fullTitle
  ensureMeta('name', 'twitter:description').content = meta.description
  ensureMeta('name', 'twitter:image').content = meta.ogImage ?? `${base}/og-default.png`

  const script = jsonLdScript()
  if (meta.jsonLd) script.textContent = JSON.stringify(meta.jsonLd)
  else script.remove()

  document.body.dataset.prerenderReady = 'true'
}

/**
 * @param meta null until the page's data arrives; the composable also clears
 *   `prerender-ready` so a prerender run waits for the real content.
 */
export function usePageMeta(meta: Ref<PageMeta | null | undefined>): void {
  const route = useRoute()

  function sync(): void {
    if (meta.value) {
      apply(meta.value, route.path)
    } else {
      document.body.dataset.prerenderReady = 'false'
    }
  }

  // Metadata strings are data, but og:locale follows the switcher.
  watch([meta, localeSignal], sync, { immediate: true })
  onBeforeUnmount(() => {
    document.body.dataset.prerenderReady = 'false'
  })
}
