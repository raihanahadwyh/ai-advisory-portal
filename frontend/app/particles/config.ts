export interface ParticleConfig {
  /** All particles. The first `nodeShare` of them can be linked; the rest are fine dust. */
  count: number
  nodeShare: number
  clusters: number
  connectionDistance: number
  maxConnections: number // for each node
  particleSize: number
  movementSpeed: number
  movementRange: number
  connectionOpacity: number
  pointerInfluence: number
  maxPixelRatio: number
}

const DESKTOP: ParticleConfig = {
  count: 14_000,
  nodeShare: 0.18,
  clusters: 26,
  connectionDistance: 0.8,
  maxConnections: 3,
  particleSize: 0.052,
  movementSpeed: 1,
  movementRange: 0.4,
  connectionOpacity: 0.5,
  pointerInfluence: 0.3,
  maxPixelRatio: 1.5,
}

export function configFor(width: number): ParticleConfig {
  if (width < 640) return { ...DESKTOP, count: 3_000, clusters: 16, connectionDistance: 1.1 }
  if (width < 1100) return { ...DESKTOP, count: 7_000, clusters: 24, connectionDistance: 0.95 }
  return DESKTOP
}

/** Used in order when the device cannot keep up. Quality is only ever lowered, so it cannot flicker between levels. */
export interface Quality { particles: number; connections: number; pixelRatio: number; frameGap: number }
export const QUALITY: Quality[] = [
  { particles: 1, connections: 1, pixelRatio: 1.5, frameGap: 0 },
  { particles: 0.6, connections: 0.8, pixelRatio: 1, frameGap: 0 },
  { particles: 0.35, connections: 0.5, pixelRatio: 1, frameGap: 32 }, // about 30 frames a second
  { particles: 0.2, connections: 0.4, pixelRatio: 0.75, frameGap: 48 }, // about 20
]
/** Slower than this on average, in milliseconds a frame, counts as struggling. */
export const SLOW_FRAME = 26

export const PALETTE = {
  primary: '#4cc9b0',
  secondary: '#42a5b8',
  highlight: '#c2f3e9',
  connection: '#317f78',
}
