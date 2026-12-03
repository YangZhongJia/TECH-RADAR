<script setup lang="ts">
/**
 * Decorative WebGL globe behind the hero.
 *
 * The body is one matte shader sphere: no texture, no grid, and brand blue is
 * spent only on the fresnel rim. The only satellites are up to 30 sprites, one
 * per GitHub project in the live ranking. Each is pinned by a hash of its name
 * (so a project never wanders between visits), sized by its star count, and
 * pulses when it gained stars since the previous snapshot.
 *
 * The host is decorative and `pointer-events: none`, so the hero's own links
 * keep receiving clicks; hover is observed on `window` and projected onto the
 * canvas. When WebGL is unavailable, the pointer is coarse, or the user asks
 * for reduced motion, no context is created and the static `.hero-media` image
 * stays visible underneath.
 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { Sprite, SpriteMaterial, Texture, WebGLRenderer } from 'three'
import { api } from '@/api/client'
import { themeSignal, type Theme } from '@/utils/theme'

interface GlobeEntry {
  name: string
  metric_value: number | null
  delta: number | null
}

interface GlobePoint {
  sprite: Sprite
  material: SpriteMaterial
  label: string
  scale: number
  /** Brightness relative to the largest star count in the set. */
  weight: number
  pulses: boolean
  phase: number
  cycle: number
}

type ThreeModule = typeof import('three')

const props = defineProps<{ entries?: GlobeEntry[] }>()
/**
 * Fired once a real context is drawing. The host is transparent, so the parent
 * keeps the static cut-out until this says the fallback is no longer needed.
 */
const emit = defineEmits<{ live: [] }>()

// A dense field is exactly what this must avoid: the cap is part of the design.
const MAX_POINTS = 30
const RADIUS = 1
const CAMERA_FOV = 32
/** Share of the host's shorter side the sphere occupies. */
const FIT = 0.94
/** Base drift: ~150s per turn, and the live rate breathes around it. */
const BASE_SPIN = (Math.PI * 2) / 150
/** Share of a pulse cycle spent bright, so a blink stays brief. */
const PULSE_WIDTH = 0.055
const POINT_MIN = 0.03
const POINT_SPAN = 0.085

interface Palette {
  deep: number
  slate: number
  rim: number
  rimGain: number
  point: number
  pointOpacity: number
  additive: boolean
}

const PALETTES: Record<Theme, Palette> = {
  dark: {
    deep: 0x080c14,
    slate: 0x151d2b,
    rim: 0x3b82f6,
    rimGain: 0.3,
    point: 0x9fb8d8,
    pointOpacity: 0.62,
    additive: true,
  },
  light: {
    // Washed out on purpose: on a near-white page a solid sphere reads as a
    // misplaced object, so it becomes a pale disc with only its edge defined.
    deep: 0xd3dde9,
    slate: 0xeaf0f7,
    rim: 0x2563eb,
    rimGain: 0.22,
    point: 0x2563eb,
    pointOpacity: 0.5,
    additive: false,
  },
}

const BODY_VERTEX = `
varying vec3 vNormalView;
varying vec3 vViewDir;
void main() {
  vec4 viewPosition = modelViewMatrix * vec4(position, 1.0);
  vNormalView = normalize(normalMatrix * normal);
  vViewDir = normalize(-viewPosition.xyz);
  gl_Position = projectionMatrix * viewPosition;
}
`

const BODY_FRAGMENT = `
uniform vec3 uDeep;
uniform vec3 uSlate;
uniform vec3 uRim;
uniform float uRimGain;
varying vec3 vNormalView;
varying vec3 vViewDir;
void main() {
  vec3 n = normalize(vNormalView);
  vec3 v = normalize(vViewDir);
  // One soft key light and no specular: matte metal, not glass.
  float key = clamp(dot(n, normalize(vec3(-0.42, 0.46, 0.78))), 0.0, 1.0);
  // Flatten the falloff: a matte body barely changes tone across its face.
  vec3 body = mix(uDeep, uSlate, 0.25 + 0.75 * smoothstep(0.02, 0.96, key));
  // Brand blue appears only where the surface turns away from the viewer.
  float rim = pow(1.0 - clamp(dot(n, v), 0.0, 1.0), 5.5);
  gl_FragColor = vec4(body + uRim * rim * uRimGain, 1.0);
  #include <colorspace_fragment>
}
`

const host = ref<HTMLElement | null>(null)
const canvasNode = ref<HTMLCanvasElement | null>(null)
const tip = ref<HTMLElement | null>(null)

let disposed = false
let applyEntries: ((list: GlobeEntry[]) => void) | null = null
let applyPalette: ((theme: Theme) => void) | null = null
let teardown: (() => void) | null = null

function supportsWebGL(): boolean {
  try {
    const probe = document.createElement('canvas')
    const gl = (probe.getContext('webgl2') ?? probe.getContext('webgl')) as WebGLRenderingContext | null
    if (!gl) return false
    gl.getExtension('WEBGL_lose_context')?.loseContext()
    return true
  } catch {
    return false
  }
}

function createRenderer(THREE: ThreeModule, canvas: HTMLCanvasElement): WebGLRenderer | null {
  try {
    const renderer = new THREE.WebGLRenderer({
      canvas,
      alpha: true,
      antialias: true,
      powerPreference: 'low-power',
    })
    renderer.setClearAlpha(0)
    renderer.outputColorSpace = THREE.SRGBColorSpace
    return renderer
  } catch {
    return null
  }
}

/** FNV-1a: stable across sessions and platforms, so a project never wanders. */
function hash32(value: string): number {
  let h = 0x811c9dc5
  for (let i = 0; i < value.length; i += 1) {
    h ^= value.charCodeAt(i)
    h = Math.imul(h, 0x01000193)
  }
  return h >>> 0
}

/** Golden-ratio scramble so neighbouring names land far apart on the sphere. */
function unitHash(hash: number, salt: number): number {
  const mixed = Math.imul(hash ^ salt, 0x9e3779b1) >>> 0
  return (mixed % 1000003) / 1000003
}

/** Area-uniform placement: latitude from one mix, azimuth from a second. */
function spherePoint(name: string): { x: number; y: number; z: number } {
  const seed = hash32(name)
  const y = 1 - 2 * unitHash(seed, 0x5f356495)
  const azimuth = unitHash(seed, 0x27d4eb2f) * Math.PI * 2
  const ring = Math.sqrt(Math.max(0, 1 - y * y))
  const radius = RADIUS * 1.008
  return {
    x: Math.cos(azimuth) * ring * radius,
    y: y * radius,
    z: Math.sin(azimuth) * ring * radius,
  }
}

async function entriesFromApi(): Promise<GlobeEntry[]> {
  try {
    const res = await api.overview()
    const rankings = res.data.rankings
    const ranking = rankings.find((r) => r.entity_type === 'project') ?? rankings[0]
    return ranking?.entries ?? []
  } catch {
    return []
  }
}

onMounted(async () => {
  const hostRef = host.value
  const canvasRef = canvasNode.value
  if (!hostRef || !canvasRef) return
  // Settled non-null aliases: the async continuations below lose narrowing.
  const element: HTMLElement = hostRef
  const canvas: HTMLCanvasElement = canvasRef
  const media = window.matchMedia?.bind(window)
  if (!media) return
  if (media('(prefers-reduced-motion: reduce)').matches) return
  // Coarse pointers get no globe: it would sit under a thumb and cost frames
  // for ambience nobody is hovering.
  if (media('(hover: none)').matches) return
  // Mirrors the scoped rule below: narrow layouts keep the static cut-out
  // instead of a sphere behind the stacked copy.
  if (media('(max-width: 900px)').matches) return
  if (!supportsWebGL()) return

  const loaded = await import('three').catch(() => null)
  if (!loaded || disposed) return
  const THREE: ThreeModule = loaded

  const created = createRenderer(THREE, canvas)
  if (!created) return
  const renderer: WebGLRenderer = created

  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera(CAMERA_FOV, 1, 0.1, 40)
  camera.position.set(0, 0, 3.7)

  // The tilt is a fixed parent so the pole never stares at the viewer and the
  // spin still runs about the tilted axis.
  const tilt = new THREE.Group()
  tilt.rotation.x = 0.14
  const spin = new THREE.Group()
  tilt.add(spin)
  scene.add(tilt)

  const palette = { ...PALETTES[themeSignal.value] }
  const uniforms = {
    uDeep: { value: new THREE.Color(palette.deep) },
    uSlate: { value: new THREE.Color(palette.slate) },
    uRim: { value: new THREE.Color(palette.rim) },
    uRimGain: { value: palette.rimGain },
  }
  const bodyMaterial = new THREE.ShaderMaterial({
    uniforms,
    vertexShader: BODY_VERTEX,
    fragmentShader: BODY_FRAGMENT,
  })
  const body = new THREE.Mesh(new THREE.SphereGeometry(RADIUS, 96, 64), bodyMaterial)
  spin.add(body)

  const pointGroup = new THREE.Group()
  spin.add(pointGroup)
  const points: GlobePoint[] = []
  const sprites: Sprite[] = []
  let hovered: GlobePoint | null = null

  const glow = createGlowTexture(THREE)
  if (!glow) {
    renderer.dispose()
    return
  }

  const raycaster = new THREE.Raycaster()
  const pointerNdc = new THREE.Vector2()
  const probePosition = new THREE.Vector3()
  const cameraDirection = new THREE.Vector3()

  let frameHandle = 0
  let hoverFrame = 0
  let scrollFrame = 0
  let running = false
  let visible = true
  let fade = 1
  let elapsed = 0
  let last = 0
  let pendingX = 0
  let pendingY = 0

  function setHover(point: GlobePoint | null, x = 0, y = 0) {
    if (point !== hovered) {
      if (hovered) hovered.sprite.scale.setScalar(hovered.scale)
      if (point) point.sprite.scale.setScalar(point.scale * 1.3)
      hovered = point
    }
    const tipEl = tip.value
    if (!tipEl) return
    if (!point) {
      tipEl.classList.remove('is-on')
      return
    }
    if (tipEl.textContent !== point.label) tipEl.textContent = point.label
    // Near the top edge the label hangs below the dot: the hero clips overflow.
    const lift = y < 64 ? 'translate(-50%, 26%)' : 'translate(-50%, -150%)'
    tipEl.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0) ${lift}`
    tipEl.classList.add('is-on')
  }

  function resolveHover() {
    hoverFrame = 0
    const rect = canvas.getBoundingClientRect()
    const inside =
      pendingX >= rect.left && pendingX <= rect.right && pendingY >= rect.top && pendingY <= rect.bottom
    if (!inside || !running || !rect.width || !rect.height) {
      setHover(null)
      return
    }
    pointerNdc.set(
      ((pendingX - rect.left) / rect.width) * 2 - 1,
      -((pendingY - rect.top) / rect.height) * 2 + 1,
    )
    raycaster.setFromCamera(pointerNdc, camera)
    camera.getWorldDirection(cameraDirection)
    let found: GlobePoint | null = null
    for (const hit of raycaster.intersectObjects(sprites, false)) {
      const point = hit.object.userData.point as GlobePoint | undefined
      if (!point) continue
      // Sprites have no back face; reject the half that the sphere hides.
      probePosition.setFromMatrixPosition(point.sprite.matrixWorld)
      if (probePosition.dot(cameraDirection) > 0) continue
      found = point
      break
    }
    setHover(found, pendingX - rect.left, pendingY - rect.top)
  }

  function onPointerMove(event: PointerEvent) {
    pendingX = event.clientX
    pendingY = event.clientY
    if (hoverFrame) return
    hoverFrame = requestAnimationFrame(resolveHover)
  }

  function updatePoints(time: number) {
    camera.getWorldDirection(cameraDirection)
    for (const point of points) {
      // Depth-testing a billboard against the sphere shaves it into a crescent
      // near the limb, so back-facing dots are culled by their own normal and
      // the sprites draw without a depth test.
      probePosition.setFromMatrixPosition(point.sprite.matrixWorld)
      point.sprite.visible = probePosition.dot(cameraDirection) < -0.02
      let alpha = palette.pointOpacity * point.weight
      if (point.pulses) {
        // Own cycle per point, so a batch of new stars never flashes in sync.
        const local = (time / point.cycle + point.phase) % 1
        if (local < PULSE_WIDTH) alpha += Math.sin((local / PULSE_WIDTH) * Math.PI) * 0.5
      }
      if (point === hovered) alpha += 0.2
      point.material.opacity = Math.min(1, alpha)
    }
  }

  function tick(now: number) {
    frameHandle = 0
    if (!running) return
    // Clamp so a paused tab does not teleport the rotation on return.
    const delta = Math.min((now - last) / 1000, 0.1)
    last = now
    elapsed += delta
    // Drift, not a motor: the rate breathes between 0.6x and 1.4x base.
    spin.rotation.y += BASE_SPIN * (1 + 0.4 * Math.sin(elapsed * 0.085)) * delta
    updatePoints(elapsed)
    renderer.render(scene, camera)
    frameHandle = requestAnimationFrame(tick)
  }

  function syncLoop() {
    const should = visible && !document.hidden && fade > 0.01
    if (should && !running) {
      running = true
      last = performance.now()
      frameHandle = requestAnimationFrame(tick)
    } else if (!should && running) {
      running = false
      if (frameHandle) cancelAnimationFrame(frameHandle)
      frameHandle = 0
      if (hoverFrame) cancelAnimationFrame(hoverFrame)
      hoverFrame = 0
      setHover(null)
    }
  }

  function readScroll() {
    scrollFrame = 0
    // Fully gone by one viewport: the globe must never compete with content.
    fade = Math.max(0, Math.min(1, 1 - window.scrollY / (window.innerHeight || 1)))
    canvas.style.opacity = fade.toFixed(3)
    if (fade <= 0.01) setHover(null)
    syncLoop()
  }

  function onScroll() {
    if (scrollFrame) return
    scrollFrame = requestAnimationFrame(readScroll)
  }

  function onVisibility() {
    syncLoop()
  }

  function resize() {
    const rect = element.getBoundingClientRect()
    const width = Math.max(1, Math.round(rect.width))
    const height = Math.max(1, Math.round(rect.height))
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.setSize(width, height, false)
    const aspect = width / height
    camera.aspect = aspect
    const half = Math.tan((CAMERA_FOV * Math.PI) / 360)
    // Fit the sphere to the shorter side, whichever one that is.
    camera.position.z = 1 / (FIT * half * Math.min(1, aspect))
    camera.updateProjectionMatrix()
    renderer.render(scene, camera)
  }

  function clearPoints() {
    for (const point of points) {
      pointGroup.remove(point.sprite)
      point.material.dispose()
    }
    points.length = 0
    sprites.length = 0
    hovered = null
    const tipEl = tip.value
    if (tipEl) tipEl.classList.remove('is-on')
  }

  function applyEntriesImpl(list: GlobeEntry[]) {
    clearPoints()
    const seen = new Set<string>()
    const picked: GlobeEntry[] = []
    for (const entry of list) {
      if (picked.length >= MAX_POINTS) break
      const name = entry?.name
      if (typeof name !== 'string' || !name || seen.has(name)) continue
      seen.add(name)
      picked.push(entry)
    }
    if (!picked.length) {
      syncLoop()
      return
    }
    let peak = 0
    for (const entry of picked) peak = Math.max(peak, entry.metric_value ?? 0)
    if (peak <= 0) peak = 1
    for (const entry of picked) {
      const norm = Math.max(0, Math.min(1, (entry.metric_value ?? 0) / peak))
      const material = new THREE.SpriteMaterial({
        map: glow,
        color: 0xffffff,
        transparent: true,
        opacity: 0,
        depthTest: false,
        depthWrite: false,
        sizeAttenuation: true,
      })
      const sprite = new THREE.Sprite(material)
      const position = spherePoint(entry.name)
      sprite.position.set(position.x, position.y, position.z)
      const scale = POINT_MIN + POINT_SPAN * norm
      sprite.scale.setScalar(scale)
      const seed = hash32(entry.name)
      const point: GlobePoint = {
        sprite,
        material,
        label: entry.name,
        scale,
        weight: 0.78 + 0.22 * norm,
        pulses: (entry.delta ?? 0) !== 0,
        phase: (seed % 997) / 997,
        // 6-12s between pulses, offset by the name hash.
        cycle: 6 + (((seed >>> 9) % 1000) / 1000) * 6,
      }
      sprite.userData.point = point
      points.push(point)
      sprites.push(sprite)
      pointGroup.add(sprite)
    }
    applyPaletteImpl(themeSignal.value)
    syncLoop()
  }

  function applyPaletteImpl(theme: Theme) {
    const next = PALETTES[theme]
    uniforms.uDeep.value.setHex(next.deep)
    uniforms.uSlate.value.setHex(next.slate)
    uniforms.uRim.value.setHex(next.rim)
    uniforms.uRimGain.value = next.rimGain
    palette.pointOpacity = next.pointOpacity
    palette.additive = next.additive
    for (const point of points) {
      point.material.color.setHex(next.point)
      // Additive reads as light on a dark body; on the pale body it would wash
      // the dot out, so light theme composites normally.
      point.material.blending = next.additive ? THREE.AdditiveBlending : THREE.NormalBlending
    }
  }

  applyEntries = applyEntriesImpl
  applyPalette = applyPaletteImpl

  const resizeObserver = new ResizeObserver(() => resize())
  resizeObserver.observe(element)
  const intersectionObserver = new IntersectionObserver((observed) => {
    visible = Boolean(observed[0]?.isIntersecting)
    syncLoop()
  })
  intersectionObserver.observe(element)

  window.addEventListener('pointermove', onPointerMove, { passive: true })
  window.addEventListener('scroll', onScroll, { passive: true })
  document.addEventListener('visibilitychange', onVisibility)

  teardown = () => {
    running = false
    if (frameHandle) cancelAnimationFrame(frameHandle)
    if (hoverFrame) cancelAnimationFrame(hoverFrame)
    if (scrollFrame) cancelAnimationFrame(scrollFrame)
    frameHandle = 0
    hoverFrame = 0
    scrollFrame = 0
    resizeObserver.disconnect()
    intersectionObserver.disconnect()
    window.removeEventListener('pointermove', onPointerMove)
    window.removeEventListener('scroll', onScroll)
    document.removeEventListener('visibilitychange', onVisibility)
    clearPoints()
    glow.dispose()
    body.geometry.dispose()
    bodyMaterial.dispose()
    renderer.dispose()
    renderer.forceContextLoss()
  }

  resize()
  readScroll()
  emit('live')
  const initial = props.entries
  const list = initial?.length ? initial : await entriesFromApi()
  if (disposed) return
  applyEntriesImpl(list)
})

/** Soft round falloff: one shared texture for every project dot. */
function createGlowTexture(THREE: ThreeModule): Texture | null {
  const size = 64
  const surface = document.createElement('canvas')
  surface.width = size
  surface.height = size
  const ctx = surface.getContext('2d')
  if (!ctx) return null
  const gradient = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2)
  gradient.addColorStop(0, 'rgba(255, 255, 255, 1)')
  gradient.addColorStop(0.3, 'rgba(255, 255, 255, 0.9)')
  gradient.addColorStop(0.62, 'rgba(255, 255, 255, 0.35)')
  gradient.addColorStop(0.85, 'rgba(255, 255, 255, 0.08)')
  gradient.addColorStop(1, 'rgba(255, 255, 255, 0)')
  ctx.fillStyle = gradient
  ctx.fillRect(0, 0, size, size)
  const texture = new THREE.CanvasTexture(surface)
  texture.colorSpace = THREE.SRGBColorSpace
  return texture
}

watch(themeSignal, (theme) => applyPalette?.(theme))
watch(
  () => props.entries,
  (list) => {
    if (list?.length) applyEntries?.(list)
  },
)

onBeforeUnmount(() => {
  disposed = true
  teardown?.()
  teardown = null
  applyEntries = null
  applyPalette = null
})
</script>

<template>
  <div ref="host" class="radar-globe" aria-hidden="true">
    <canvas ref="canvasNode" class="radar-globe__canvas"></canvas>
    <div ref="tip" class="radar-globe__tip" role="presentation"></div>
  </div>
</template>

<style scoped>
.radar-globe {
  position: absolute;
  /* Sits where the static earth cut-out sits, right of the copy. */
  inset: 0 0 0 30%;
  z-index: -1;
  /* Decorative: the canvas never swallows a click meant for the hero links. */
  pointer-events: none;
}

.radar-globe__canvas {
  display: block;
  width: 100%;
  height: 100%;
}

.radar-globe__tip {
  position: absolute;
  top: 0;
  left: 0;
  max-width: 240px;
  padding: 5px 9px;
  border: 1px solid var(--border);
  border-radius: 7px;
  background: color-mix(in srgb, var(--surface-2) 92%, transparent);
  color: var(--fg);
  font-size: 11.5px;
  font-weight: 500;
  line-height: 1.3;
  letter-spacing: 0.01em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  opacity: 0;
  transition: opacity 140ms ease;
  /* Never takes focus, never takes the pointer. */
  pointer-events: none;
  will-change: transform;
  backdrop-filter: blur(6px);
}

.radar-globe__tip.is-on {
  opacity: 1;
}

@media (max-width: 900px) {
  .radar-globe {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .radar-globe {
    display: none;
  }
}
</style>
