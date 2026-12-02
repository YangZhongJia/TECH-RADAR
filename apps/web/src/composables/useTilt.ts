/**
 * Pointer-driven 3D tilt with damping.
 *
 * The card behaves like a weighted plate: the target angle follows the cursor,
 * but the rendered angle chases it through a critically-damped spring, so the
 * surface lags and settles instead of snapping. Only `transform` and a
 * gradient's position are written, so no layout is invalidated.
 *
 * Disabled for coarse pointers and for users who ask for reduced motion.
 */
import { onBeforeUnmount, onMounted, watch, type Ref } from 'vue'

const MAX_TILT_DEG = 7
// Spring constants tuned by feel: stiff enough to track, soft enough to glide.
const STIFFNESS = 0.075
const DAMPING = 0.78

export interface TiltOptions {
  maxTilt?: number
  /** Extra depth in px so the card sits above its own shadow. */
  lift?: number
}

export function useTilt(target: Ref<HTMLElement | null>, options: TiltOptions = {}) {
  const maxTilt = options.maxTilt ?? MAX_TILT_DEG
  const lift = options.lift ?? 10

  let element: HTMLElement | null = null
  let frame = 0
  // Current and target angles, in degrees.
  let currentX = 0
  let currentY = 0
  let targetX = 0
  let targetY = 0
  let velocityX = 0
  let velocityY = 0
  // Highlight position, 0-100%.
  let glowX = 50
  let glowY = 50
  let targetGlowX = 50
  let targetGlowY = 50
  let active = false
  let enabled = false

  function render() {
    if (!element) return
    element.style.transform =
      `perspective(1100px) rotateX(${currentX.toFixed(3)}deg) ` +
      `rotateY(${currentY.toFixed(3)}deg) translateZ(${lift}px)`
    element.style.setProperty('--tilt-glow-x', `${glowX.toFixed(2)}%`)
    element.style.setProperty('--tilt-glow-y', `${glowY.toFixed(2)}%`)
    // Fade the highlight in while engaged, out once settled back to level.
    const energy = Math.min(1, (Math.abs(currentX) + Math.abs(currentY)) / (maxTilt * 1.4))
    element.style.setProperty('--tilt-glow', energy.toFixed(3))
  }

  function step() {
    // Critically-damped-ish integration: velocity accumulates toward the target,
    // is bled off by damping, then the angle moves by the remaining velocity.
    velocityX = (targetX - currentX) * STIFFNESS + velocityX * DAMPING
    velocityY = (targetY - currentY) * STIFFNESS + velocityY * DAMPING
    currentX += velocityX
    currentY += velocityY
    glowX += (targetGlowX - glowX) * 0.12
    glowY += (targetGlowY - glowY) * 0.12

    const settled =
      !active &&
      Math.abs(currentX) < 0.01 &&
      Math.abs(currentY) < 0.01 &&
      Math.abs(velocityX) < 0.01 &&
      Math.abs(velocityY) < 0.01

    if (settled) {
      currentX = 0
      currentY = 0
      velocityX = 0
      velocityY = 0
      render()
      frame = 0
      return
    }
    render()
    frame = requestAnimationFrame(step)
  }

  function ensureRunning() {
    if (!frame) frame = requestAnimationFrame(step)
  }

  function onPointerMove(event: PointerEvent) {
    if (!enabled || !element) return
    const rect = element.getBoundingClientRect()
    if (!rect.width || !rect.height) return
    // -1..1 relative to the card centre.
    const px = (event.clientX - rect.left) / rect.width
    const py = (event.clientY - rect.top) / rect.height
    const nx = px * 2 - 1
    const ny = py * 2 - 1
    // Moving right tilts the card's right edge away, which reads as following.
    targetY = nx * maxTilt
    targetX = -ny * maxTilt
    targetGlowX = px * 100
    targetGlowY = py * 100
    active = true
    ensureRunning()
  }

  function onPointerLeave() {
    if (!enabled) return
    active = false
    targetX = 0
    targetY = 0
    targetGlowX = 50
    targetGlowY = 50
    ensureRunning()
  }

  function attach(node: HTMLElement | null) {
    if (element) {
      element.removeEventListener('pointermove', onPointerMove)
      element.removeEventListener('pointerleave', onPointerLeave)
    }
    element = node
    if (!element) return
    if (!enabled) {
      element.style.removeProperty('transform')
      return
    }
    element.addEventListener('pointermove', onPointerMove)
    element.addEventListener('pointerleave', onPointerLeave)
  }

  onMounted(() => {
    // Touch devices get no tilt: the effect needs a hovering pointer, and
    // tilting under a thumb fights the scroll gesture.
    const media = window.matchMedia?.bind(window)
    enabled = !media?.('(hover: none)').matches && !media?.('(prefers-reduced-motion: reduce)').matches
    attach(target.value)
  })

  // The card often mounts behind a loading state, so the ref is still null when
  // the component mounts. Bind as soon as the element actually exists.
  watch(target, (node) => attach(node))

  onBeforeUnmount(() => {
    if (frame) cancelAnimationFrame(frame)
    frame = 0
    if (!element) return
    element.removeEventListener('pointermove', onPointerMove)
    element.removeEventListener('pointerleave', onPointerLeave)
    element.style.removeProperty('transform')
    element.style.removeProperty('--tilt-glow')
  })
}
