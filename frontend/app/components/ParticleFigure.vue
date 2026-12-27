<script setup lang="ts">
import { sampleShape } from '~/particles/shapes'
import type { ShapeName } from '~/particles/shapes'

/** A small illustration made of points. It is drawn once, and turns gently only while `active`. */
const props = withDefaults(defineProps<{ shape: ShapeName; count?: number; turn?: number; tilt?: number; active?: boolean }>(), { count: 1700, turn: -0.55, tilt: 0.26 })
const canvas = useTemplateRef<HTMLCanvasElement>('canvas')
const { theme } = useTheme()
let frame = 0
let sway = 0
let last = 0
let clock = 0
let watcher: ResizeObserver | undefined

const points = computed(() => sampleShape(props.shape, props.count))
// Fits any shape: half its height, half its width at any turn, and its middle.
const bounds = computed(() => {
  let top = -9, bottom = 9, wide = 0
  for (const { at: [x, y, z] } of points.value) {
    top = Math.max(top, y)
    bottom = Math.min(bottom, y)
    wide = Math.max(wide, Math.hypot(x, z))
  }
  return { middle: (top + bottom) / 2, tall: (top - bottom) / 2 + wide * Math.sin(props.tilt), wide }
})

function draw() {
  const el = canvas.value
  const pen = el?.getContext('2d')
  if (!el || !pen || !el.clientWidth) return
  const ratio = Math.min(devicePixelRatio || 1, 2)
  const width = el.clientWidth * ratio
  const height = el.clientHeight * ratio
  if (el.width !== Math.round(width) || el.height !== Math.round(height)) {
    el.width = Math.round(width)
    el.height = Math.round(height)
  }
  pen.clearRect(0, 0, el.width, el.height)
  pen.globalCompositeOperation = theme.value === 'dark' ? 'lighter' : 'source-over'
  const style = getComputedStyle(el)
  const [main, accentColour] = [style.getPropertyValue('--particle').trim(), style.getPropertyValue('--particle-accent').trim()]
  const { middle, tall, wide } = bounds.value
  const scale = 0.88 * Math.min(height / 2 / tall, width / 2 / wide)
  const [ct, st] = [Math.cos(props.turn + sway), Math.sin(props.turn + sway)]
  const [cp, sp] = [Math.cos(props.tilt), Math.sin(props.tilt)]
  const dot = Math.max(1, Math.min(1.6, scale / ratio / 60)) * ratio
  for (const { at: [px, py, pz], light, accent } of points.value) {
    const x = px * ct + pz * st
    const z1 = pz * ct - px * st
    const y = (py - middle) * cp - z1 * sp
    const z = (py - middle) * sp + z1 * cp
    const near = 9 / (9 - z)
    pen.globalAlpha = Math.min(1, (0.14 + 0.86 * light) * (0.7 + 0.18 * z))
    pen.fillStyle = accent ? accentColour! : main!
    pen.fillRect(width / 2 + x * scale * near, height / 2 - y * scale * near, dot, dot)
  }
}
function step(now: number) {
  const seconds = Math.min(0.05, (now - last) / 1000)
  last = now
  if (props.active) clock += seconds
  const goal = props.active ? 0.45 * Math.sin(clock * 0.9) : 0
  sway += (goal - sway) * Math.min(1, seconds * 5)
  draw()
  frame = props.active || Math.abs(sway) > 0.004 ? requestAnimationFrame(step) : 0
}
watch(() => props.active, (active) => {
  if (!active || frame || matchMedia('(prefers-reduced-motion: reduce)').matches) return
  clock = 0
  last = performance.now()
  frame = requestAnimationFrame(step)
})
watch(() => [props.shape, theme.value], () => nextTick(draw))
onMounted(() => {
  watcher = new ResizeObserver(draw)
  watcher.observe(canvas.value!)
})
onBeforeUnmount(() => {
  watcher?.disconnect()
  cancelAnimationFrame(frame)
})
</script>

<template>
  <div class="figure" aria-hidden="true"><canvas ref="canvas" /></div>
</template>

<style scoped>
.figure { position: relative; width: 100%; height: 200px; }
canvas { position: absolute; inset: 0; width: 100%; height: 100%; }
</style>
