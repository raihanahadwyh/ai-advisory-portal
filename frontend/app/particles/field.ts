// The four target positions of every particle, and the links. Runs once per visit. No Three.js, so it can be tested alone.
import type { ParticleConfig } from './config.ts'
import { bell, seeded } from './random.ts'
import { sampleShape } from './shapes.ts'

export interface Field {
  count: number
  nodes: number // the first particles; only these are linked
  field: Float32Array // x, y, z for each particle, as in the next three
  network: Float32Array
  dispersed: Float32Array
  robot: Float32Array // in the robot's own units; the scene decides its place and size
  traits: Float32Array // for each particle: delay, phase, 1 if part of the robot, brightness in the robot
  looks: Float32Array // for each particle: size, tone (0 white, 1 lavender, 2 purple), 1 if lavender in the robot
  links: Uint32Array // pairs of node numbers
}

export function createField(config: ParticleConfig, seed = 21): Field {
  const random = seeded(seed)
  const normal = () => bell(random)
  const { count } = config
  const nodes = Math.round(count * config.nodeShare)
  const result: Field = {
    count,
    nodes,
    field: new Float32Array(count * 3),
    network: new Float32Array(count * 3),
    dispersed: new Float32Array(count * 3),
    robot: new Float32Array(count * 3),
    traits: new Float32Array(count * 4),
    looks: new Float32Array(count * 3),
    links: new Uint32Array(),
  }

  // The network is a wide flowing band of uneven clusters, joined by curved strands. It dips in the middle,
  // below the headline, and rises at both sides.
  const centres = Array.from({ length: config.clusters }, (_, i) => {
    const x = -13 + (26 * (i + random())) / config.clusters
    return { x, y: -3 + 0.026 * x * x + Math.sin(x * 0.55 + 0.4) * 0.9 + normal() * 0.95, z: -4 + 6.5 * random(), radius: 0.35 + 0.95 * random() ** 2 }
  })
  const strands = centres.flatMap((a) =>
    centres
      .filter((b) => b !== a)
      .sort((b, c) => apart(a, b) - apart(a, c))
      .slice(0, 2)
      .map((b) => ({ a, b, bend: [normal() * 0.6, normal() * 0.6, normal() * 0.5] as const })),
  )
  const clumps = Array.from({ length: 10 }, (_, i) => [-14 + 2.8 * (i + random()), normal() * 3.4, -5 + 7 * random()] as const)

  for (let i = 0; i < count; i++) {
    const node = i < nodes
    // Stage 1: no structure, but not an even spread either
    const clump = clumps[Math.floor(random() * clumps.length)]!
    const loose = random() < 0.6
    const start = loose
      ? [-16 + 32 * random(), -7.5 + 15 * random(), -8 + 12 * random()]
      : [clump[0] + normal() * 3, clump[1] + normal() * 2.2, clump[2] + normal() * 1.8]
    result.field.set(start, i * 3)

    // Stage 2
    const kind = random()
    let place: number[]
    if (kind < (node ? 0.46 : 0.36)) {
      const c = centres[Math.floor(random() * centres.length)]!
      place = [c.x + normal() * c.radius, c.y + normal() * c.radius, c.z + normal() * c.radius]
    } else if (node || kind < 0.86) {
      const { a, b, bend } = strands[Math.floor(random() * strands.length)]!
      const t = random()
      const arc = 4 * t * (1 - t)
      const spread = node ? 0.12 : 0.3
      place = [
        a.x + (b.x - a.x) * t + bend[0] * arc + normal() * spread,
        a.y + (b.y - a.y) * t + bend[1] * arc + normal() * spread,
        a.z + (b.z - a.z) * t + bend[2] * arc + normal() * spread,
      ]
    } else place = start
    result.network.set(place, i * 3)

    // Stage 3: outwards from where it was, so it reads as expansion
    result.dispersed.set([place[0]! * 1.35 + normal() * 1.6, (place[1]! + 1.5) * 1.8 + normal() * 1.9, place[2]! * 1.1 + normal() * 1.4], i * 3)

    for (const stage of [result.field, result.network, result.dispersed]) stage[i * 3]! *= config.spread

    const tone = random()
    result.looks.set([config.particleSize * (node ? 0.8 + 2 * random() ** 7 : 0.4 + 0.5 * random()), tone < 0.86 ? 0 : tone < 0.96 ? 1 : 2, 0], i * 3)
    result.traits.set([random(), random() * Math.PI * 2, 0, 0], i * 4)
  }

  // Stage 4. Particles and robot points are matched from left to right, so nobody has to cross the whole screen.
  const members: number[] = []
  for (let i = 0; i < count; i++) if (random() < config.robotShare) members.push(i)
  members.sort((a, b) => result.dispersed[a * 3]! - result.dispersed[b * 3]!)
  const points = sampleShape('robot', members.length).sort((a, b) => a.at[0] - b.at[0])
  members.forEach((particle, k) => {
    const point = points[k]!
    result.robot.set(point.at, particle * 3)
    result.traits.set([1, point.light], particle * 4 + 2)
    result.looks[particle * 3 + 2] = point.accent ? 1 : 0
  })
  result.links = linkNearby(result.network, nodes, config.connectionDistance, config.maxConnections)
  return result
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
