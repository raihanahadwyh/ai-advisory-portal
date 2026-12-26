// Where the particles are and which ones are linked. Plain arithmetic with no Three.js, so it can be tested alone.
import type { ParticleConfig } from './config'

export interface Field {
  positions: Float32Array // x, y, z of each particle; nodes come first
  tones: Float32Array // 0 primary, 1 secondary, 2 highlight
  sizes: Float32Array
  phases: Float32Array
  nodes: number
  links: Uint32Array // pairs of node numbers
}

/** A small seeded generator (mulberry32), so the network looks the same on every visit. */
export function seeded(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** Seed 382 was chosen by eye: it keeps the dense parts beside the headline, not behind it. */
export function createField(config: ParticleConfig, seed = 382): Field {
  const random = seeded(seed)
  const normal = () => Math.sqrt(-2 * Math.log(1 - random())) * Math.cos(2 * Math.PI * random())

  // Uneven cluster centres in a wide, shallow volume that is denser towards the right, away from the headline.
  const centres = Array.from({ length: config.clusters }, () => {
    const x = -12 + 23.5 * random() ** 0.6
    return { x, y: normal() * 1.9 + Math.sin(x * 0.42 + 0.6) * 1.5, z: -5 + 7.5 * random(), radius: 0.4 + 0.95 * random() ** 2 }
  })
  // Curved strands join each cluster to its two nearest neighbours.
  const strands = centres.flatMap((a) =>
    centres
      .filter((b) => b !== a)
      .sort((b, c) => apart(a, b) - apart(a, c))
      .slice(0, 2)
      .map((b) => ({ a, b, bend: [normal() * 0.7, normal() * 0.7, normal() * 0.5] as const })),
  )

  const nodes = Math.round(config.count * config.nodeShare)
  const positions = new Float32Array(config.count * 3)
  const tones = new Float32Array(config.count)
  const sizes = new Float32Array(config.count)
  const phases = new Float32Array(config.count)

  for (let i = 0; i < config.count; i++) {
    const node = i < nodes
    const kind = random()
    let x: number, y: number, z: number
    if (kind < (node ? 0.5 : 0.42)) {
      const c = centres[Math.floor(random() * centres.length)]!
      x = c.x + normal() * c.radius
      y = c.y + normal() * c.radius
      z = c.z + normal() * c.radius
    } else if (kind < (node ? 1 : 0.88)) {
      const { a, b, bend } = strands[Math.floor(random() * strands.length)]!
      const t = random()
      const arc = 4 * t * (1 - t)
      const loose = node ? 0.12 : 0.26
      x = a.x + (b.x - a.x) * t + bend[0] * arc + normal() * loose
      y = a.y + (b.y - a.y) * t + bend[1] * arc + normal() * loose
      z = a.z + (b.z - a.z) * t + bend[2] * arc + normal() * loose
    } else {
      x = -15 + 30 * random()
      y = normal() * 4
      z = -7 + 10 * random()
    }
    positions.set([x, y, z], i * 3)
    const tone = random()
    tones[i] = tone < 0.64 ? 0 : tone < 0.93 ? 1 : 2
    sizes[i] = config.particleSize * (node ? 0.9 + 2.6 * random() ** 7 : 0.4 + 0.45 * random())
    phases[i] = random() * Math.PI * 2
  }
  return { positions, tones, sizes, phases, nodes, links: linkNearby(positions, nodes, config.connectionDistance, config.maxConnections) }
}

const apart = (a: { x: number; y: number; z: number }, b: { x: number; y: number; z: number }) =>
  (a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2

/**
 * Links each node to a few of its nearest neighbours. Nodes are put into boxes as wide as the longest link,
 * so each one is compared only with nodes in its own and the adjoining boxes, not with every other node.
 */
export function linkNearby(positions: Float32Array, nodes: number, distance: number, limit: number): Uint32Array {
  const box = (i: number, axis: number) => Math.floor(positions[i * 3 + axis]! / distance)
  const boxes = new Map<string, number[]>()
  for (let i = 0; i < nodes; i++) {
    const key = `${box(i, 0)},${box(i, 1)},${box(i, 2)}`
    const members = boxes.get(key)
    if (members) members.push(i)
    else boxes.set(key, [i])
  }

  const used = new Uint8Array(nodes)
  const links: number[] = []
  for (let i = 0; i < nodes; i++) {
    const near: { j: number; d: number }[] = []
    for (let x = -1; x <= 1; x++) for (let y = -1; y <= 1; y++) for (let z = -1; z <= 1; z++) {
      for (const j of boxes.get(`${box(i, 0) + x},${box(i, 1) + y},${box(i, 2) + z}`) ?? []) {
        if (j <= i) continue // each pair once
        const d = Math.hypot(
          positions[i * 3]! - positions[j * 3]!,
          positions[i * 3 + 1]! - positions[j * 3 + 1]!,
          positions[i * 3 + 2]! - positions[j * 3 + 2]!,
        )
        if (d < distance) near.push({ j, d })
      }
    }
    near.sort((a, b) => a.d - b.d)
    for (const { j } of near) {
      if (used[i]! >= limit) break
      if (used[j]! >= limit) continue
      used[i]!++
      used[j]!++
      links.push(i, j)
    }
  }
  return Uint32Array.from(links)
}
