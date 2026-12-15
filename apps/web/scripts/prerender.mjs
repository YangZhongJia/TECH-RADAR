/**
 * Render each public /testing route to static HTML after the build.
 *
 * Crawlers and social fetchers only read HTML; a 1.6 KB SPA shell shows them
 * nothing. This walks the sitemap, renders the whitelisted paths with a real
 * browser, waits for the app to declare its data is in, and writes the result
 * back over dist/. It never touches production URLs: the base is the internal
 * web service.
 */
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { chromium } from 'playwright-core'

const BASE = (process.env.PRERENDER_BASE_URL || 'http://web').replace(/\/$/, '')
const LIMIT = Number(process.env.PRERENDER_LIMIT || 100)
const OUT = process.env.PRERENDER_OUT || 'dist'
const READY_TIMEOUT = 15000

// P0 renders the channel and the landing pages. The rest of the 700+ pages
// still get the SPA shell, which is exactly what they had before.
const ALLOW = [
  /^\/$/,
  /^\/testing$/,
  /^\/testing\/tools$/,
  /^\/testing\/tools\/[^/]+$/,
  /^\/testing\/reviews$/,
  /^\/testing\/reviews\/[^/]+$/,
  /^\/subscribe(\/.*)?$/,
]

function allowed(path) {
  return ALLOW.some((re) => re.test(path))
}

async function fetchSitemap() {
  for (let attempt = 1; attempt <= 5; attempt += 1) {
    try {
      const res = await fetch(`${BASE}/sitemap.xml`)
      if (res.ok) return await res.text()
    } catch (err) {
      console.warn(`sitemap attempt ${attempt} failed: ${err.message}`)
    }
    await new Promise((r) => setTimeout(r, 6000))
  }
  throw new Error('sitemap unreachable after 5 attempts')
}

function pathsFrom(xml) {
  const locs = [...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1])
  const seen = new Set()
  const out = []
  for (const loc of locs) {
    let path
    try {
      path = new URL(loc).pathname
    } catch {
      continue
    }
    if (!allowed(path) || seen.has(path)) continue
    seen.add(path)
    out.push(path)
  }
  return out.slice(0, LIMIT)
}

function outFile(path) {
  if (path === '/') return join(OUT, 'index.html')
  return join(OUT, path.replace(/^\//, '').replace(/\/$/, ''), 'index.html')
}

async function renderOnce(browser, path) {
  const page = await browser.newPage()
  try {
    await page.emulateMedia({ reducedMotion: 'reduce' })
    // `networkidle` never settles once analytics beacons fire, and it made this
    // pass skip every page against a dev server. Readiness is the app's own
    // signal, so wait for that instead.
    await page.goto(new URL(path, BASE).toString(), { waitUntil: 'domcontentloaded', timeout: READY_TIMEOUT })
    // Every rendered route must declare readiness; without it the page would be
    // written as an empty shell and silently replace a working SPA fallback.
    await page.waitForSelector('body[data-prerender-ready="true"]', { timeout: READY_TIMEOUT })
    return await page.content()
  } finally {
    await page.close()
  }
}

async function main() {
  const xml = await fetchSitemap()
  const paths = pathsFrom(xml)
  console.log(`prerender: ${paths.length} paths`)
  const browser = await chromium.launch()
  let ok = 0
  const failed = []
  try {
    for (const path of paths) {
      let html = null
      for (let attempt = 1; attempt <= 3 && !html; attempt += 1) {
        try {
          html = await renderOnce(browser, path)
        } catch (err) {
          if (attempt === 3) console.warn(`skip ${path}: ${err.message.slice(0, 120)}`)
        }
      }
      if (!html) {
        failed.push(path)
        continue
      }
      const file = outFile(path)
      await mkdir(dirname(file), { recursive: true })
      await writeFile(file, html, 'utf8')
      ok += 1
    }
  } finally {
    await browser.close()
  }
  console.log(`prerender done: ok=${ok} failed=${failed.length}`)
  if (failed.length) console.log(`failed: ${failed.join(', ')}`)
}

main().catch((err) => {
  console.error(err)
  process.exit(1)
})
