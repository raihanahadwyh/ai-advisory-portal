import { AdditiveBlending, BufferAttribute, BufferGeometry, Group, LineSegments, PerspectiveCamera, Points, Scene, ShaderMaterial, Vector3, WebGLRenderer } from 'three'
import { configFor, PALETTE, QUALITY, SLOW_FRAME } from './config'
import { createField } from './field'
import type { Field } from './field'
import { lineFragment, lineVertex, pointFragment, pointVertex } from './shaders'

export type NetworkState = 'running' | 'paused' | 'still' | 'unavailable'
export interface Network {
  setPaused(paused: boolean): void
  destroy(): void
}

const CAMERA_DISTANCE = 14
const FIELD_OF_VIEW = 45
const HALF_HEIGHT = CAMERA_DISTANCE * Math.tan((FIELD_OF_VIEW * Math.PI) / 360)
const WINDOW = { frames: 45, time: 1000 } // speed is judged after this many frames or milliseconds

/** Draws the network inside `host`. Returns null when WebGL is unavailable. */
export function createNetwork(host: HTMLElement, onState: (state: NetworkState, quality: number) => void): Network | null {
  const canvas = document.createElement('canvas')
  // Asking for the context first lets us fall back quietly; Three.js would log an error.
  const context = canvas.getContext('webgl2', { alpha: true, antialias: false, powerPreference: 'low-power' })
  if (!context) return null

  const config = configFor(host.clientWidth)
  const field = createField(config)
  const renderer = new WebGLRenderer({ canvas, context, alpha: true, antialias: false })
  renderer.setClearColor(0x000000, 0)
  const scene = new Scene()
  const camera = new PerspectiveCamera(FIELD_OF_VIEW, 1, 0.1, 60)
  const group = new Group()
  scene.add(group)

  const shared = {
    uTime: { value: 40 }, // the still frame uses this moment too
    uRange: { value: config.movementRange },
    uPointer: { value: new Vector3(0, 0, 0) },
    uHighlight: { value: colour(PALETTE.highlight) },
  }
  const scale = { value: 1 }
  const points = new Points(pointGeometry(field), material(pointVertex, pointFragment, {
    ...shared, uScale: scale, uPrimary: { value: colour(PALETTE.primary) }, uSecondary: { value: colour(PALETTE.secondary) },
  }))
  const lines = new LineSegments(lineGeometry(field), material(lineVertex, lineFragment, {
    ...shared, uReach: { value: config.connectionDistance }, uOpacity: { value: config.connectionOpacity }, uConnection: { value: colour(PALETTE.connection) },
  }))
  points.frustumCulled = lines.frustumCulled = false // the shader moves them, so Three.js cannot judge
  group.add(lines, points)
  host.append(canvas)

  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)')
  const finePointer = matchMedia('(hover: hover) and (pointer: fine)')
  let level = 0
  let frame = 0 // 0: not running
  let last = 0
  let measured = 0
  let measuredTime = 0
  let slowWindows = 0
  let warmedUp = false
  let paused = false
  let onScreen = true
  let lost = false
  const target = { x: 0, y: 0, strength: 0, lookX: 0, lookY: 0 }

  function resize() {
    const { clientWidth: width, clientHeight: height } = host
    if (!width || !height) return
    const ratio = Math.min(devicePixelRatio || 1, config.maxPixelRatio, QUALITY[level]!.pixelRatio)
    renderer.setPixelRatio(ratio)
    renderer.setSize(width, height, false)
    camera.aspect = width / height
    camera.updateProjectionMatrix()
    scale.value = (height * ratio) / (2 * Math.tan((FIELD_OF_VIEW * Math.PI) / 360))
    // On a tall screen only a slice is visible, so bring the denser part into view.
    group.position.x = camera.aspect < 1 ? -5 : 0
    if (!frame) draw()
  }
  function draw() {
    if (!lost) renderer.render(scene, camera)
  }

  function tick(now: number) {
    frame = requestAnimationFrame(tick)
    const gap = now - last
    if (gap < QUALITY[level]!.frameGap) return
    last = now
    const seconds = Math.min(gap, 60) / 1000 // no jump after a stall
    shared.uTime.value += seconds * config.movementSpeed

    const ease = 1 - Math.exp(-seconds * 2.5)
    const pointer = shared.uPointer.value
    pointer.x += (target.x - pointer.x) * ease
    pointer.y += (target.y - pointer.y) * ease
    pointer.z += (target.strength - pointer.z) * ease
    camera.position.x += (target.lookX - camera.position.x) * ease * 0.6
    camera.position.y += (target.lookY - camera.position.y) * ease * 0.6
    draw()
    judgeSpeed(gap)
  }
  function judgeSpeed(gap: number) {
    measured++
    measuredTime += gap
    if (measured < WINDOW.frames && measuredTime < WINDOW.time) return
    const average = measuredTime / measured
    measured = measuredTime = 0
    if (!warmedUp) { warmedUp = true; return } // the first frames include loading work
    slowWindows = average > Math.max(SLOW_FRAME, QUALITY[level]!.frameGap * 1.6) ? slowWindows + 1 : 0
    if (slowWindows < 2 || level === QUALITY.length - 1) return
    slowWindows = 0
    level++
    const quality = QUALITY[level]!
    // Nodes come first in the buffer, so the ends of the links always stay visible.
    points.geometry.setDrawRange(0, Math.max(field.nodes, Math.round(config.count * quality.particles)))
    lines.geometry.setDrawRange(0, Math.round((field.links.length / 2) * quality.connections) * 2)
    resize()
    report()
  }

  /** The one place that starts or stops the loop, so there can never be two. */
  function update() {
    const run = !paused && !lost && onScreen && !document.hidden && !reducedMotion.matches
    if (run && !frame) {
      last = performance.now()
      measured = measuredTime = 0
      frame = requestAnimationFrame(tick)
    } else if (!run && frame) {
      cancelAnimationFrame(frame)
      frame = 0
    }
    if (reducedMotion.matches) {
      shared.uPointer.value.set(0, 0, 0)
      camera.position.set(0, 0, CAMERA_DISTANCE)
      draw()
    }
    report()
  }
  const report = () => onState(lost ? 'unavailable' : reducedMotion.matches ? 'still' : frame ? 'running' : 'paused', level)

  function movePointer(event: PointerEvent) {
    if (!frame || event.pointerType === 'touch' || !finePointer.matches) return
    const box = host.getBoundingClientRect()
    const x = ((event.clientX - box.left) / box.width) * 2 - 1
    const y = 1 - ((event.clientY - box.top) / box.height) * 2
    target.x = x * HALF_HEIGHT * camera.aspect - group.position.x
    target.y = y * HALF_HEIGHT
    target.strength = Math.abs(y) > 1 ? 0 : config.pointerInfluence
    target.lookX = x * 0.45
    target.lookY = y * 0.25
  }
  function releasePointer() {
    target.strength = target.lookX = target.lookY = 0
  }
  function loseContext(event: Event) {
    event.preventDefault() // allows the browser to restore it
    lost = true
    update()
  }
  function restoreContext() {
    lost = false
    update()
    draw()
  }

  camera.position.z = CAMERA_DISTANCE
  const listeners = new AbortController() // removes every listener below in one call
  const { signal } = listeners
  addEventListener('pointermove', movePointer, { passive: true, signal })
  document.documentElement.addEventListener('pointerleave', releasePointer, { signal })
  document.addEventListener('visibilitychange', update, { signal })
  reducedMotion.addEventListener('change', update, { signal })
  canvas.addEventListener('webglcontextlost', loseContext, { signal })
  canvas.addEventListener('webglcontextrestored', restoreContext, { signal })
  const sizes = new ResizeObserver(resize)
  sizes.observe(host)
  const visibility = new IntersectionObserver(([entry]) => {
    onScreen = entry!.isIntersecting
    update()
  })
  visibility.observe(host)
  resize()
  update()

  return {
    setPaused(value) {
      paused = value
      update()
    },
    destroy() {
      cancelAnimationFrame(frame)
      frame = 0
      listeners.abort()
      sizes.disconnect()
      visibility.disconnect()
      for (const item of [points, lines]) {
        item.geometry.dispose()
        item.material.dispose()
      }
      renderer.dispose()
      renderer.forceContextLoss() // browsers allow only a few contexts, so give this one back now
      canvas.remove()
    },
  }
}

function pointGeometry(field: Field) {
  const geometry = new BufferGeometry()
  geometry.setAttribute('position', new BufferAttribute(field.positions, 3))
  geometry.setAttribute('aSize', new BufferAttribute(field.sizes, 1))
  geometry.setAttribute('aTone', new BufferAttribute(field.tones, 1))
  geometry.setAttribute('aPhase', new BufferAttribute(field.phases, 1))
  return geometry
}

function lineGeometry({ positions, phases, links }: Field) {
  const here = new Float32Array(links.length * 3)
  const other = new Float32Array(links.length * 3)
  const end = new Float32Array(links.length)
  const flow = new Float32Array(links.length)
  links.forEach((node, i) => {
    const far = links[i ^ 1]! // the other half of the pair
    here.set(positions.subarray(node * 3, node * 3 + 3), i * 3)
    other.set(positions.subarray(far * 3, far * 3 + 3), i * 3)
    end[i] = i % 2
    const phase = phases[links[i - (i % 2)]!]! / (Math.PI * 2)
    flow[i] = phase < 0.22 ? phase / 0.22 : -1
  })
  const geometry = new BufferGeometry()
  geometry.setAttribute('position', new BufferAttribute(here, 3))
  geometry.setAttribute('aOther', new BufferAttribute(other, 3))
  geometry.setAttribute('aEnd', new BufferAttribute(end, 1))
  geometry.setAttribute('aFlow', new BufferAttribute(flow, 1))
  return geometry
}

function material(vertexShader: string, fragmentShader: string, uniforms: ShaderMaterial['uniforms']) {
  return new ShaderMaterial({ vertexShader, fragmentShader, uniforms, transparent: true, depthWrite: false, depthTest: false, blending: AdditiveBlending })
}

/** The shaders write screen colours directly, so the hex value is used as it is. */
function colour(hex: string) {
  const value = Number.parseInt(hex.slice(1), 16)
  return new Vector3((value >> 16) / 255, ((value >> 8) & 255) / 255, (value & 255) / 255)
}
