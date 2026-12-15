/**
 * First-touch acquisition attribution.
 *
 * The first visit that carries `utm_*` (or any referrer) becomes the touch every
 * subscribe and event payload reports. Later campaign links update `last` only:
 * a reader arriving through a launch post and returning from a newsletter must
 * still be credited to the launch post.
 */

const STORAGE_KEY = 'techradar:attribution'
const TTL_MS = 30 * 24 * 60 * 60 * 1000

const UTM_KEYS = ['source', 'medium', 'campaign', 'content', 'term'] as const

export interface AttributionTouch {
  utm: Record<string, string>
  referrer: string | null
  at: number
}

interface StoredAttribution {
  first: AttributionTouch
  last: AttributionTouch
}

export interface EventAttribution {
  utm: Record<string, string>
  referrer: string | null
}

export const TRACKED_EVENTS = [
  'page_view',
  'subscribe_view',
  'subscribe_submit',
  'subscribe_confirm',
  'unsubscribe',
  'tool_outbound_click',
  'review_view',
] as const

export type TrackedEvent = (typeof TRACKED_EVENTS)[number]

const ALLOWED = new Set<string>(TRACKED_EVENTS)

function currentTouch(): AttributionTouch {
  const params = new URLSearchParams(window.location.search)
  const utm: Record<string, string> = {}
  for (const key of UTM_KEYS) {
    const value = params.get(`utm_${key}`)
    if (value) utm[key] = value
  }
  const referrer = document.referrer && document.referrer !== window.location.href ? document.referrer : null
  return { utm, referrer, at: Date.now() }
}

function isFresh(value: unknown): value is StoredAttribution {
  if (!value || typeof value !== 'object') return false
  const stored = value as Partial<StoredAttribution>
  if (!stored.first || !stored.last) return false
  if (typeof stored.first.at !== 'number') return false
  return Date.now() - stored.first.at < TTL_MS
}

function read(): StoredAttribution | null {
  for (const store of [localStorage, sessionStorage]) {
    try {
      const raw = store.getItem(STORAGE_KEY)
      if (!raw) continue
      const parsed: unknown = JSON.parse(raw)
      if (isFresh(parsed)) return parsed
    } catch {
      // Try the other store; a blocked localStorage must not lose this visit.
    }
  }
  return null
}

function write(stored: StoredAttribution): void {
  const raw = JSON.stringify(stored)
  try {
    localStorage.setItem(STORAGE_KEY, raw)
  } catch {
    // Storage may be blocked; the session copy below still covers this visit.
  }
  try {
    sessionStorage.setItem(STORAGE_KEY, raw)
  } catch {
    // Ignore: attribution is best-effort and must never break the page.
  }
}

/** Read the stored first touch, capturing it on the first call of the visit. */
export function getAttribution(): StoredAttribution {
  const stored = read()
  const touch = currentTouch()
  if (stored) {
    // Only a touch with signal replaces `last`; an internal navigation has none.
    if (Object.keys(touch.utm).length || touch.referrer) {
      stored.last = touch
      write(stored)
    }
    return stored
  }
  const fresh: StoredAttribution = { first: touch, last: touch }
  write(fresh)
  return fresh
}

/** The payload shape both /subscriptions and /events accept. */
export function eventAttribution(): EventAttribution {
  const { first } = getAttribution()
  return { utm: { ...first.utm }, referrer: first.referrer }
}

/** Decorate a vendor link so the vendor can see the referral in its analytics. */
export function outboundUrl(url: string, campaign: string): string {
  try {
    const target = new URL(url)
    target.searchParams.set('utm_source', 'techradar')
    target.searchParams.set('utm_medium', 'referral')
    target.searchParams.set('utm_campaign', campaign)
    return target.toString()
  } catch {
    return url
  }
}

/**
 * Fire-and-forget analytics. Names outside the PRD whitelist are dropped before
 * they reach the network: a typo must not create a phantom funnel step.
 */
export function track(name: TrackedEvent, metadata: Record<string, unknown> = {}): void {
  if (!ALLOWED.has(name)) return
  try {
    const { utm, referrer } = eventAttribution()
    void fetch('/api/v1/events', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      keepalive: true,
      body: JSON.stringify({
        name,
        path: window.location.pathname,
        referrer,
        utm,
        metadata,
      }),
    }).catch(() => {})
  } catch {
    // Analytics must never affect the page.
  }
}
