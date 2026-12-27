import { AdditiveBlending, NormalBlending, BufferAttribute, BufferGeometry, LineSegments, PerspectiveCamera, Points, Scene, ShaderMaterial, Vector3, Vector4, WebGLRenderer } from 'three'
import { configFor, PALETTES, QUALITY, SLOW_FRAME } from './config'
import { createField } from './field'
import type { Field } from './field'
import { lineFragment, lineVertex, pointFragment, pointVertex } from './shaders'
import { momentAt, STILL_MOMENT, TARGETS } from './timeline'
import type { Stage } from './timeline'

export type NetworkState = 'running' | 'paused' | 'still' | 'unavailable'
export interface Network {
  setPaused(paused: boolean): void
  destroy(): void
}

const CAMERA_DISTANCE = 14
const FIELD_OF_VIEW = 45
const HALF_HEIGHT = CAMERA_DISTANCE * Math.tan((FIELD_OF_VIEW * Math.PI) / 360)
const ROBOT_TOP = 2.72 // its height above its own centre
const WINDOW = { frames: 45, time: 1000 } // speed is judged after this many frames or milliseconds

/** Draws the particles inside `host`, keeping them faint behind `text`. Returns null when WebGL is unavailable. */
export function createNetwork(host: HTMLElement, text: HTMLElement, theme: keyof typeof PALETTES, onState: (state: NetworkState, quality: number, stage: Stage) => void): Network | null {
  const canvas = document.createElement('canvas')
  // Asking for the context first lets us fall back quietly; Three.js would log an error.
  const context = canvas.getContext('webgl2', { alpha: true, antialias: false, powerPreference: 'low-power' })
  if (!context) return null

  const config = configFor(host.clientWidth)
  const palette = PALETTES[theme]
  const field = createField(config)
  const renderer = new WebGLRenderer({ canvas, context, alpha: true, antialias: false })
  renderer.setClearColor(0x000000, 0)
  const scene = new Scene()
  const camera = new PerspectiveCamera(FIELD_OF_VIEW, 1, 0.1, 60)

  // Both materials share these objects, so one change moves particles and lines together.
  const shared = {
    uTime: { value: 0 },
    uFrom: { value: new Vector4() },
    uTo: { value: new Vector4() },
    uProgress: { value: 0 },
    uRobot: { value: new Vector3(0, 0, 1) },
    uTurn: { value: 0 },
    uPointer: { value: new Vector3(0, 0, 0) },
    uQuiet: { value: new Vector4(0, 0, 1, 1) },
    uWhite: { value: colour(palette.main) },
    uLavender: { value: colour(palette.highlight) },
  }
  const scale = { value: 1 }
  const links = { value: 0 }
  const points = new Points(pointGeometry(field), material(theme, pointVertex, pointFragment, { ...shared, uScale: scale, uPurple: { value: colour(palette.second) } }))
  const lines = new LineSegments(lineGeometry(field), material(theme, lineVertex, lineFragment, { ...shared, uLinks: links, uReach: { value: config.connectionDistance }, uOpacity: { value: config.connectionOpacity } }))
  points.frustumCulled = lines.frustumCulled = false // the shader moves them, so Three.js cannot judge
  scene.add(lines, points)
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
  let story = 0 // seconds into the story
  let stage: Stage = 'field'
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
    makeRoom(width, height)
    if (!frame) draw()
  }
  /** Measures the text, so the robot can stand below it and other particles can be dimmed behind it. */
  function makeRoom(width: number, height: number) {
    const box = host.getBoundingClientRect()
    const words = text.getBoundingClientRect()
    const x = (words.left + words.width / 2 - box.left) / width
    const y = (words.top + words.height / 2 - box.top) / height
    shared.uQuiet.value.set(x * 2 - 1, 1 - y * 2, Math.min(1.6, (words.width / width) * 1.02), words.height / height)
    const top = HALF_HEIGHT * (1 - (2 * (words.bottom - box.top + 26)) / height) // where the head may begin
    const size = Math.min(1.75, Math.max(0.62, (top + HALF_HEIGHT) / 2.75), (HALF_HEIGHT * camera.aspect * 2) / 3.1)
    shared.uRobot.value.set(0, top - ROBOT_TOP * size, size)
  }
  /** Sets the two targets for this moment of the story. */
  function tell() {
    const moment = momentAt(story)
    shared.uFrom.value.fromArray(TARGETS.map((t) => Number(t === moment.from)))
    shared.uTo.value.fromArray(TARGETS.map((t) => Number(t === moment.to)))
    shared.uProgress.value = moment.progress
    shared.uTurn.value = 0.26 * Math.sin(story * 0.42)
    links.value = moment.links
    lines.visible = moment.links > 0.002
    const next = moment.progress < 0.5 ? moment.from : moment.to
    if (next !== stage) {
      stage = next
      report()
    }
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
    story += seconds * config.movementSpeed
    tell()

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
      story = STILL_MOMENT
      tell()
      shared.uTurn.value = 0.16
      draw()
    }
    report()
  }
  const report = () => onState(lost ? 'unavailable' : reducedMotion.matches ? 'still' : frame ? 'running' : 'paused', level, stage)

  function movePointer(event: PointerEvent) {
    if (!frame || event.pointerType === 'touch' || !finePointer.matches) return
    const box = host.getBoundingClientRect()
    const x = ((event.clientX - box.left) / box.width) * 2 - 1
    const y = 1 - ((event.clientY - box.top) / box.height) * 2
    target.x = x * HALF_HEIGHT * camera.aspect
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
  sizes.observe(text) // fonts can change its height
  resize()
  tell()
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
  geometry.setAttribute('position', new BufferAttribute(field.field, 3))
  geometry.setAttribute('aNetwork', new BufferAttribute(field.network, 3))
  geometry.setAttribute('aDispersed', new BufferAttribute(field.dispersed, 3))
  geometry.setAttribute('aRobot', new BufferAttribute(field.robot, 3))
  geometry.setAttribute('aTraits', new BufferAttribute(field.traits, 4))
  geometry.setAttribute('aLook', new BufferAttribute(field.looks, 3))
  return geometry
}

function lineGeometry(field: Field) {
  const { links } = field
  const ends = links // each entry is one end of a line
  const others = links.map((_, i) => links[i ^ 1]!) // the other half of the pair
  const pick = (from: Float32Array, size: number, who: Uint32Array) => {
    const out = new Float32Array(who.length * size)
    who.forEach((particle, i) => out.set(from.subarray(particle * size, (particle + 1) * size), i * size))
    return new BufferAttribute(out, size)
  }
  const geometry = new BufferGeometry()
  for (const [who, names] of [
    [ends, ['position', 'aNetwork', 'aDispersed', 'aRobot', 'aTraits']],
    [others, ['aOtherField', 'aOtherNetwork', 'aOtherDispersed', 'aOtherRobot', 'aOtherTraits']],
  ] as const) {
    geometry.setAttribute(names[0], pick(field.field, 3, who))
    geometry.setAttribute(names[1], pick(field.network, 3, who))
    geometry.setAttribute(names[2], pick(field.dispersed, 3, who))
    geometry.setAttribute(names[3], pick(field.robot, 3, who))
    geometry.setAttribute(names[4], pick(field.traits, 4, who))
  }
  const link = new Float32Array(links.length * 2)
  links.forEach((_, i) => {
    const phase = field.traits[links[i - (i % 2)]! * 4 + 1]! / (Math.PI * 2)
    link.set([i % 2, phase < 0.24 ? phase / 0.24 : -1], i * 2)
  })
  geometry.setAttribute('aLink', new BufferAttribute(link, 2))
  return geometry
}

function material(theme: keyof typeof PALETTES, vertexShader: string, fragmentShader: string, uniforms: ShaderMaterial['uniforms']) {
  return new ShaderMaterial({ vertexShader, fragmentShader, uniforms, transparent: true, depthWrite: false, depthTest: false, blending: theme === 'dark' ? AdditiveBlending : NormalBlending })
}

/** The shaders write screen colours directly, so the hex value is used as it is. */
function colour(hex: string) {
  const value = Number.parseInt(hex.slice(1), 16)
  return new Vector3((value >> 16) / 255, ((value >> 8) & 255) / 255, (value & 255) / 255)
}
