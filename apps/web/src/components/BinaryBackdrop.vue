<script setup lang="ts">
/**
 * Ambient binary background.
 *
 * A sparse field of 0/1 glyphs drifting diagonally behind everything. It is
 * decorative only: fixed, aria-hidden, pointer-events none, and rendered on its
 * own canvas layer below the app shell, so it can never cover or intercept
 * content. Motion is slow and low-contrast by design — this is texture, not an
 * effect.
 */
import { onBeforeUnmount, onMounted, ref } from 'vue'

interface Glyph {
  x: number
  y: number
  size: number
  speed: number
  // Horizontal drift is a fraction of vertical, giving the diagonal flow.
  drift: number
  char: string
  alpha: number
  // Per-glyph phase so the fades are not synchronised.
  phase: number
  fadeSpeed: number
}

const canvas = ref<HTMLCanvasElement | null>(null)

let ctx: CanvasRenderingContext2D | null = null
let glyphs: Glyph[] = []
let frame = 0
let lastTime = 0
let width = 0
let height = 0
let dpr = 1
let running = false
let resizeObserver: ResizeObserver | null = null

const GLYPH_COUNT_DESKTOP = 46
const MIN_ALPHA = 0.08
const MAX_ALPHA = 0.15
// Slow enough to read as drift rather than animation.
const SPEED_MIN = 4
const SPEED_MAX = 11

function seed(count: number) {
  glyphs = Array.from({ length: count }, () => ({
    x: Math.random() * width,
    y: Math.random() * height,
    size: 11 + Math.random() * 7,
    speed: SPEED_MIN + Math.random() * (SPEED_MAX - SPEED_MIN),
    drift: 0.28 + Math.random() * 0.22,
    char: Math.random() < 0.5 ? '0' : '1',
    alpha: MIN_ALPHA,
    phase: Math.random() * Math.PI * 2,
    fadeSpeed: 0.18 + Math.random() * 0.22,
  }))
}

function resize() {
  const node = canvas.value
  if (!node) return
  dpr = Math.min(window.devicePixelRatio || 1, 2)
  width = window.innerWidth
  height = window.innerHeight
  node.width = Math.floor(width * dpr)
  node.height = Math.floor(height * dpr)
  node.style.width = `${width}px`
  node.style.height = `${height}px`
  ctx = node.getContext('2d')
  if (!ctx) return
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  if (!glyphs.length) seed(GLYPH_COUNT_DESKTOP)
  // Re-flow glyphs that fell outside the new viewport.
  for (const g of glyphs) {
    if (g.x > width) g.x = Math.random() * width
    if (g.y > height) g.y = Math.random() * height
  }
  draw(0)
}

function draw(delta: number) {
  if (!ctx) return
  ctx.clearRect(0, 0, width, height)
  const tone = getComputedStyle(document.documentElement).getPropertyValue('--muted').trim() || '#8892a6'
  ctx.fillStyle = tone
  ctx.textBaseline = 'middle'
  ctx.textAlign = 'center'

  for (const g of glyphs) {
    // Diagonal drift: down and to the right, wrapping at the edges.
    g.y += g.speed * delta
    g.x += g.speed * g.drift * delta
    if (g.y - g.size > height) {
      g.y = -g.size
      g.x = Math.random() * width
      g.char = Math.random() < 0.5 ? '0' : '1'
    }
    if (g.x - g.size > width) g.x = -g.size

    // Slow independent breathing between the alpha bounds.
    g.phase += g.fadeSpeed * delta
    const wave = (Math.sin(g.phase) + 1) / 2
    g.alpha = MIN_ALPHA + wave * (MAX_ALPHA - MIN_ALPHA)

    ctx.globalAlpha = g.alpha
    ctx.font = `${g.size}px var(--font-mono, ui-monospace, monospace)`
    ctx.fillText(g.char, g.x, g.y)
  }
  ctx.globalAlpha = 1
}

function loop(now: number) {
  if (!running) return
  // Clamp the delta so a backgrounded tab does not teleport the field on return.
  const delta = Math.min((now - lastTime) / 1000, 0.05)
  lastTime = now
  draw(delta)
  frame = requestAnimationFrame(loop)
}

onMounted(() => {
  const media = window.matchMedia?.bind(window)
  const reduced = media?.('(prefers-reduced-motion: reduce)').matches
  const coarse = media?.('(hover: none)').matches
  // No motion on touch or for reduced-motion users; the layer simply stays off.
  if (reduced || coarse) return

  resize()
  running = true
  lastTime = performance.now()
  frame = requestAnimationFrame(loop)

  resizeObserver = new ResizeObserver(() => resize())
  resizeObserver.observe(document.documentElement)

  // Pause while the tab is hidden so the animation costs nothing in the background.
  document.addEventListener('visibilitychange', onVisibility)
})

function onVisibility() {
  if (document.hidden) {
    running = false
    if (frame) cancelAnimationFrame(frame)
    frame = 0
  } else if (canvas.value) {
    running = true
    lastTime = performance.now()
    frame = requestAnimationFrame(loop)
  }
}

onBeforeUnmount(() => {
  running = false
  if (frame) cancelAnimationFrame(frame)
  frame = 0
  resizeObserver?.disconnect()
  document.removeEventListener('visibilitychange', onVisibility)
})
</script>

<template>
  <canvas ref="canvas" class="binary-field" aria-hidden="true"></canvas>
</template>

<style scoped>
.binary-field {
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  /* Never paints over content: the shell sits above this layer. */
  opacity: 0.9;
}
</style>
