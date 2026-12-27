export interface ParticleConfig {
  /** All particles. The first `nodeShare` of them can be linked. */
  count: number
  nodeShare: number
  /** The share that forms the robot. The rest stay around it as a faint field. */
  robotShare: number
  clusters: number
  /** Width of the scene. Less than 1 draws it together, because a narrow screen shows only its middle. */
  spread: number
  connectionDistance: number
  maxConnections: number // for each node
  particleSize: number
  movementSpeed: number
  connectionOpacity: number
  pointerInfluence: number
  maxPixelRatio: number
}

const DESKTOP: ParticleConfig = {
  count: 15_000,
  nodeShare: 0.18,
  robotShare: 0.72,
  clusters: 30,
  spread: 1,
  connectionDistance: 0.85,
  maxConnections: 3,
  particleSize: 0.05,
  movementSpeed: 1,
  connectionOpacity: 0.34,
  pointerInfluence: 0.25,
  maxPixelRatio: 1.5,
}

export function configFor(width: number): ParticleConfig {
  if (width < 640) return { ...DESKTOP, count: 5_000, clusters: 14, spread: 0.42, connectionDistance: 0.8, robotShare: 0.8 }
  if (width < 1100) return { ...DESKTOP, count: 8_000, clusters: 22, spread: 0.75, connectionDistance: 0.9 }
  return DESKTOP
}

/** Used in order when the device cannot keep up. Quality is only ever lowered, so it cannot flicker between levels. */
export interface Quality { particles: number; connections: number; pixelRatio: number; frameGap: number }
export const QUALITY: Quality[] = [
  { particles: 1, connections: 1, pixelRatio: 1.5, frameGap: 0 },
  { particles: 0.7, connections: 0.8, pixelRatio: 1, frameGap: 0 },
  { particles: 0.45, connections: 0.5, pixelRatio: 1, frameGap: 32 }, // about 30 frames a second
  { particles: 0.3, connections: 0.4, pixelRatio: 0.75, frameGap: 48 }, // about 20
]
/** Slower than this on average, in milliseconds a frame, counts as struggling. */
export const SLOW_FRAME = 26

/** Also in tokens.css, for the small illustrations. The main colour first; the other two only as highlights. On a light page the particles are drawn like ink. */
export const PALETTES = {
  dark: { main: '#f4f2fa', highlight: '#c4b1f2', second: '#9180c5' },
  light: { main: '#2b2445', highlight: '#6a52c7', second: '#8470d0' },
}
