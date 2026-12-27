// Point clouds of the robot and of the product types. The homepage animation and the small
// illustrations use the same shapes, which keeps all imagery in one style and needs no image files.
import { seeded } from './random.ts'

type Vector = [number, number, number]
/** light: 0 to 1, how brightly the point is drawn. accent: drawn in lavender. */
export interface ShapePoint { at: Vector; light: number; accent: boolean }
type Random = () => number
interface Part { share: number; make: (random: Random) => ShapePoint | null } // null: this point is hidden, try again

const KEY_LIGHT: Vector = [-0.5, 0.62, 0.6]
const TAU = Math.PI * 2

/** Light from the upper left, plus a bright outline, gives a cloud of dots a readable form. */
function lit(at: Vector, normal: Vector, accent = false): ShapePoint | null {
  const length = Math.hypot(...normal) || 1
  const [x, y, z] = normal.map((v) => v / length) as Vector
  if (z < -0.12) return null // the far side would only blur the near side
  const facing = Math.max(0, x * KEY_LIGHT[0] + y * KEY_LIGHT[1] + z * KEY_LIGHT[2])
  const rim = (1 - Math.abs(z)) ** 2
  return { at, light: Math.min(1, 0.1 + 0.5 * facing ** 1.5 + 0.75 * rim), accent }
}
const glow = (at: Vector, light = 1, accent = true): ShapePoint => ({ at, light, accent })
const between = (a: number, b: number, t: number) => a + (b - a) * t
const mix = (a: Vector, b: Vector, t: number): Vector => [between(a[0], b[0], t), between(a[1], b[1], t), between(a[2], b[2], t)]

/** A rounded solid. A higher power is boxier; 2 is an ellipsoid. `shape` can bend it further. */
function solid(share: number, centre: Vector, size: Vector, power = 2, shape?: (p: Vector) => Vector | null, accent = false): Part {
  return { share, make(random) {
    const z = 2 * random() - 1
    const turn = random() * TAU
    const flat = Math.sqrt(1 - z * z)
    const ray: Vector = [flat * Math.cos(turn), flat * Math.sin(turn), z]
    const scale = (ray.reduce((sum, v, i) => sum + Math.abs(v / size[i]!) ** power, 0)) ** (-1 / power)
    let p = ray.map((v) => v * scale) as Vector
    const normal = p.map((v, i) => (Math.sign(v) * Math.abs(v / size[i]!) ** (power - 1)) / size[i]!) as Vector
    if (shape) {
      const bent = shape(p)
      if (!bent) return null
      p = bent
    }
    return lit([p[0] + centre[0], p[1] + centre[1], p[2] + centre[2]], normal, accent)
  } }
}
/**
 * A rounded solid drawn mostly as level contour lines, like a scan. The lines show its form far better
 * than scattered dots. `taper` gives the width at each height, from -1 (bottom) to 1 (top).
 */
function plate(share: number, centre: Vector, size: Vector, power: number, contours: number, options: { taper?: (h: number) => number; open?: (x: number, y: number, z: number) => boolean; from?: number; to?: number } = {}): Part {
  const { taper = () => 1, open, from = -1, to = 1 } = options
  const curve = (v: number) => Math.sign(v) * Math.abs(v) ** (2 / power)
  return { share, make(random) {
    const onLine = random() < 0.8
    const h = between(from, to, onLine ? (Math.floor(random() * contours) + 0.5) / contours : random())
    const width = Math.max(0, 1 - Math.abs(h) ** power) ** (1 / power) * taper(h)
    const turn = random() * TAU
    const x = size[0] * width * curve(Math.cos(turn))
    const z = size[2] * width * curve(Math.sin(turn))
    const y = size[1] * h
    if (z < -0.06 || open?.(x, y, z)) return null
    const n = (v: number, r: number) => (Math.sign(v) * Math.abs(v / (r || 1)) ** (power - 1)) / (r || 1)
    const point = lit([centre[0] + x, centre[1] + y, centre[2] + z], [n(x, size[0] * width), (Math.sign(h) * Math.abs(h) ** (power - 1)) / size[1], n(z, size[2] * width)])
    if (point && onLine) point.light = Math.min(1, point.light + 0.16)
    return point
  } }
}
/** A limb: a tube between two points whose radius can change. */
function limb(share: number, from: Vector, to: Vector, r1: number, r2: number): Part {
  return { share, make(random) {
    const t = random()
    const turn = random() * TAU
    const r = between(r1, r2, t)
    const c = mix(from, to, t)
    return lit([c[0] + r * Math.cos(turn), c[1], c[2] + r * Math.sin(turn)], [Math.cos(turn), 0, Math.sin(turn)])
  } }
}
/** A circle around an axis. */
function ring(share: number, centre: Vector, r: number, axis: 'x' | 'y' | 'z', accent = true, light = 1): Part {
  return { share, make(random) {
    const turn = random() * TAU
    const a = r * Math.cos(turn)
    const b = r * Math.sin(turn)
    const offset: Vector = axis === 'x' ? [0, a, b] : axis === 'y' ? [a, 0, b] : [a, b, 0]
    if (axis !== 'z' && offset[2] < -0.1 * r) return null
    return glow([centre[0] + offset[0], centre[1] + offset[1], centre[2] + offset[2]], light, accent)
  } }
}
function line(share: number, from: Vector, to: Vector, accent = false, light = 0.9): Part {
  return { share, make: (random) => glow(mix(from, to, random()), light, accent) }
}
/** A box: bright edges and faint faces. */
function box(share: number, [x, y, z]: Vector, [w, h, d]: Vector, accent = false): Part {
  return { share, make(random) {
    const p: Vector = [random() - 0.5, random() - 0.5, random() - 0.5]
    const side = () => (random() < 0.5 ? -0.5 : 0.5)
    const edge = random() < 0.62
    const axis = Math.floor(random() * 3)
    if (edge) { p[(axis + 1) % 3] = side(); p[(axis + 2) % 3] = side() } else p[axis] = side()
    return glow([x + p[0] * w, y + p[1] * h, z + p[2] * d], edge ? 0.9 : 0.28, accent)
  } }
}
function cylinder(share: number, [x, y, z]: Vector, r: number, h: number, accent = false): Part {
  return { share, make(random) {
    const turn = random() * TAU
    const rim = random() < 0.55
    const level = rim ? (random() < 0.5 ? -0.5 : 0.5) : random() - 0.5
    return glow([x + r * Math.cos(turn), y + level * h, z + r * Math.sin(turn)], rim ? 0.9 : 0.35, accent)
  } }
}
/** A flat disc, denser at its rim. */
function disc(share: number, [x, y, z]: Vector, r: number, accent = false): Part {
  return { share, make(random) {
    const turn = random() * TAU
    const rim = random() < 0.6
    const radius = rim ? r : r * Math.sqrt(random())
    return glow([x + radius * Math.cos(turn), y, z + radius * Math.sin(turn)], rim ? 0.95 : 0.3, accent)
  } }
}
const wheels = (share: number, x: number, y: number, z: number, r: number): Part[] =>
  [-x, x].flatMap((wx) => [-z, z].map((wz) => ({
    share, make: (random: Random) => {
      const turn = random() * TAU
      const radius = random() < 0.7 ? r : r * 0.45
      return glow([wx + (wx < 0 ? -0.04 : 0.04), y + radius * Math.sin(turn), wz + radius * Math.cos(turn)], 0.8, false)
    },
  })))

// ---- The humanoid. No face: only a visor line. About 4.7 units tall, centred on the chest.
const HEAD: Vector = [0, 2.02, 0]
const onHelmet = (x: number, y: number, out = 1.02): Vector => {
  // The point on the front of the helmet at this height and side.
  const [a, b, c] = [0.5, 0.66, 0.56]
  const narrow = 1 - 0.34 * Math.max(0, -y / b) ** 1.4
  const depth = Math.max(0, 1 - Math.abs(x / (a * narrow)) ** 2.5 - Math.abs(y / b) ** 2.5) ** (1 / 2.5)
  return [x * out, HEAD[1] + y, c * depth * out]
}
const visorEdge = (t: number): [number, number] => {
  // A long shape with round ends, drawn as one closed line.
  const turn = t * TAU
  return [0.37 * Math.sign(Math.cos(turn)) * Math.abs(Math.cos(turn)) ** 0.45, 0.06 + 0.115 * Math.sign(Math.sin(turn)) * Math.abs(Math.sin(turn)) ** 0.7]
}
const mirrored = (make: (side: -1 | 1) => Part[]) => [...make(-1), ...make(1)]

const jaw = (h: number) => 1 - 0.36 * Math.max(0, -h) ** 1.5
const ROBOT: Part[] = [
  plate(20, HEAD, [0.5, 0.66, 0.56], 2.5, 26, { taper: jaw, open: (x, y) => Math.abs(x) < 0.375 && Math.abs(y - 0.06) < 0.118 }), // the visor stays open
  { share: 3.6, make: (random) => glow(onHelmet(...visorEdge(random()))) },
  { share: 2.2, make: (random) => glow(onHelmet(between(-0.26, 0.26, random()), 0.06 + (random() - 0.5) * 0.02)) },
  { share: 1.1, make: (random) => glow(onHelmet(0, between(0.26, 0.62, random())), 0.8, false) },
  ...mirrored((s) => [
    { share: 1.1, make: (random: Random) => { const t = random(); return glow(onHelmet(s * between(0.33, 0.13, t), between(-0.08, -0.5, t ** 0.8)), 0.75, false) } }, // jaw seam
    ring(0.9, [s * 0.52, 2.04, 0.02], 0.16, 'x'),
    ring(0.5, [s * 0.55, 2.04, 0.02], 0.08, 'x', false, 0.8),
  ]),
  ...[1.34, 1.26, 1.18, 1.1].map((y, i) => ring(0.8, [0, y, 0], 0.2 + i * 0.018, 'y', i === 1, 0.75)),
  // Collar and chest: broad at the top, drawn in towards the waist
  plate(5, [0, 0.98, 0], [0.62, 0.16, 0.34], 2.4, 5),
  plate(24, [0, 0.4, 0], [0.94, 0.56, 0.47], 4, 20, { taper: (h) => 0.84 + 0.16 * h }),
  ring(1.4, [0, 0.5, 0.49], 0.145, 'z'), ring(0.7, [0, 0.5, 0.5], 0.065, 'z'),
  ...mirrored((s) => [
    line(0.9, [s * 0.15, 0.42, 0.48], [s * 0.55, 0.16, 0.45], true, 0.85),
    line(0.9, [s * 0.55, 0.16, 0.45], [s * 0.6, -0.08, 0.4], true, 0.85),
    line(0.8, [s * 0.15, 0.58, 0.48], [s * 0.72, 0.8, 0.42], false, 0.8),
    limb(1.4, [s * 0.2, 1.18, 0], [s * 0.86, 0.98, 0], 0.08, 0.1),
    // Shoulder shell: an open dome with an edge
    plate(6.5, [s * 1.14, 0.74, 0], [0.35, 0.36, 0.35], 2.2, 12, { from: -0.32, to: 1 }),
    ring(0.9, [s * 1.14, 0.62, 0], 0.335, 'y', true, 0.9),
    limb(4.2, [s * 1.19, 0.56, 0], [s * 1.27, -0.2, 0.02], 0.165, 0.14),
    ...[0.3, 0.05].map((y, i) => ring(0.35, [s * (1.215 + i * 0.026), y, 0.01], 0.156 - i * 0.008, 'y', false, 0.7)),
    solid(1.1, [s * 1.29, -0.33, 0.03], [0.15, 0.13, 0.15]),
    ring(0.6, [s * 1.3, -0.47, 0.04], 0.175, 'y', true, 0.9),
    plate(5.6, [s * 1.29, -0.92, 0.09], [0.18, 0.46, 0.18], 3.4, 15, { taper: (h) => 0.84 + 0.16 * h }),
    ring(0.4, [s * 1.28, -1.36, 0.12], 0.125, 'y', false, 0.8),
    plate(1.8, [s * 1.27, -1.58, 0.15], [0.12, 0.2, 0.1], 2.8, 6),
  ]),
  ...[-0.27, -0.38, -0.49, -0.6, -0.71].map((y, i) => plate(1.7, [0, y, 0], [0.46 - 0.05 * Math.sin((i / 4) * Math.PI), 0.045, 0.3], 2.6, 2)),
  plate(6, [0, -0.98, 0], [0.6, 0.24, 0.38], 3, 9, { taper: (h) => 0.8 + 0.2 * h }),
  ring(0.8, [0, -0.8, 0], 0.5, 'y', true, 0.7),
]

const page = (x: number, y: number, z: number, accent = false): Part[] => [
  box(9, [x, y, z], [1.7, 2.3, 0.03]),
  ...[0.75, 0.5, 0.25, 0, -0.25, -0.5].map((row, i) => line(1.4, [x - 0.6, y + row, z + 0.04], [x + (i % 3 === 2 ? 0.1 : 0.6), y + row, z + 0.04], accent && i === 1, 0.75)),
]

const SHAPES = {
  robot: ROBOT,
  documents: [...page(-0.55, -0.12, -0.5), ...page(0, 0.05, 0), ...page(0.55, 0.22, 0.5, true)],
  delivery: [
    box(20, [0, 0.1, 0], [1.3, 1.7, 1.1]), ...[-0.3, 0.1, 0.5].map((y) => line(2.5, [-0.65, y, 0.56], [0.65, y, 0.56], y === 0.5)),
    ...[-0.5, -0.1, 0.3, 0.7].map((y) => line(1, [-0.15, y, 0.57], [0.15, y, 0.57], true)),
    line(1.5, [0, 0.95, -0.4], [0, 1.5, -0.4]), box(4, [0, 1.65, -0.35], [0.7, 0.4, 0.08], true), ...wheels(1.8, 0.55, -0.95, 0.42, 0.2),
  ],
  reception: [
    cylinder(7, [0, -1.25, 0], 0.62, 0.3), limb(10, [0, -1.05, 0], [0, 0.5, 0], 0.42, 0.24), ring(1.5, [0, 0.5, 0], 0.3, 'y'),
    solid(12, [0, 1.15, 0], [0.62, 0.44, 0.24], 3.2), line(2, [-0.32, 1.17, 0.27], [0.32, 1.17, 0.27], true), box(5, [0, 0.05, 0.45], [0.75, 0.5, 0.05]),
  ],
  kiosk: [
    box(20, [0, 0.45, 0], [1.25, 2, 0.16]), box(6, [0, 0.6, 0.1], [1, 1.4, 0.02], true), ...[0.95, 0.7, 0.45].map((y) => line(1.4, [-0.35, y, 0.12], [0.35, y, 0.12])),
    box(5, [0, -0.9, 0], [0.35, 0.7, 0.14]), box(7, [0, -1.3, 0], [1.2, 0.1, 0.8]),
  ],
  security: [
    solid(14, [0, -0.35, 0], [1.05, 0.42, 0.7], 3.4), line(2.5, [-0.75, -0.3, 0.68], [0.75, -0.3, 0.68], true), limb(4, [0, 0, 0], [0, 0.85, 0], 0.1, 0.08),
    solid(7, [0, 1.12, 0], [0.33, 0.3, 0.33]), ring(2, [0, 1.12, 0.28], 0.15, 'z'), ...wheels(2.6, 0.95, -0.75, 0.55, 0.34),
  ],
  inspection: [
    box(12, [0, -0.75, 0], [1.7, 0.4, 0.95]), ...wheels(2.2, 0.7, -1.02, 0.5, 0.26), limb(5, [-0.4, -0.5, 0], [-0.55, 0.55, 0], 0.13, 0.1), solid(2.5, [-0.55, 0.62, 0], [0.17, 0.17, 0.17]),
    limb(5, [-0.5, 0.65, 0], [0.55, 1.05, 0.2], 0.1, 0.08), box(4, [0.75, 1.05, 0.25], [0.42, 0.32, 0.32], true), ring(1.4, [0.75, 1.05, 0.45], 0.1, 'z'),
  ],
  cleaning: [
    solid(18, [0, -0.2, 0], [1.05, 0.62, 0.8], 3), line(2, [-0.6, 0.12, 0.76], [0.6, 0.12, 0.76], true), disc(4, [-0.55, -0.95, 0.5], 0.42), disc(4, [0.55, -0.95, 0.5], 0.42),
    line(1.5, [-0.5, 0.4, -0.5], [-0.5, 1.15, -0.75]), line(1.5, [0.5, 0.4, -0.5], [0.5, 1.15, -0.75]), line(2, [-0.5, 1.15, -0.75], [0.5, 1.15, -0.75], true),
  ],
  disinfection: [
    cylinder(9, [0, -1.15, 0], 0.68, 0.4), cylinder(3, [0, 1.4, 0], 0.4, 0.1),
    ...Array.from({ length: 6 }, (_, i) => line(3, [0.36 * Math.cos((i * TAU) / 6), -0.92, 0.36 * Math.sin((i * TAU) / 6)], [0.36 * Math.cos((i * TAU) / 6), 1.34, 0.36 * Math.sin((i * TAU) / 6)], i % 2 === 0, 1)),
    line(3, [0, -0.92, 0], [0, 1.34, 0], false, 0.4),
  ],
  software: [
    ...[-0.75, 0, 0.75].flatMap((y, i) => [box(9, [0, y, 0], [2.1, 0.05, 1.5], i === 2), ...[-0.4, 0, 0.4].map((z) => line(1, [-0.75, y + 0.04, z], [i === 1 ? 0.2 : 0.65, y + 0.04, z], i === 2 && z === 0, 0.7))]),
    ...[[-1.05, -0.75], [1.05, -0.75], [-1.05, 0.75], [1.05, 0.75]].map(([x, z]) => line(1.2, [x!, -0.75, z!], [x!, 0.75, z!], false, 0.35)),
  ],
  telepresence: [
    ...[-0.42, 0.42].map((x) => ring(4, [x, -1.15, 0], 0.36, 'x', false, 0.9)), line(2, [-0.42, -1.15, 0], [0.42, -1.15, 0]), limb(6, [0, -1, 0], [0, 0.65, 0], 0.09, 0.06),
    box(12, [0, 1.05, 0], [1.25, 0.85, 0.09]), ring(2, [0, 1.12, 0.07], 0.17, 'z'), { share: 2.4, make: (r: Random) => { const a = r() * Math.PI; return glow([0.32 * Math.cos(a), 0.68 + 0.2 * Math.sin(a), 0.07]) } },
  ],
  drone: [
    solid(9, [0, 0, 0], [0.46, 0.2, 0.46], 2.8), solid(3, [0, -0.3, 0.2], [0.15, 0.13, 0.15], 2, undefined, true),
    ...[[-1, -1], [1, -1], [-1, 1], [1, 1]].flatMap(([x, z]) => [line(2, [x! * 0.3, 0.05, z! * 0.3], [x! * 0.98, 0.16, z! * 0.98]), disc(6, [x! * 1, 0.26, z! * 1], 0.58, z! > 0), cylinder(1, [x! * 1, 0.17, z! * 1], 0.09, 0.16)]),
    ...[-0.4, 0.4].flatMap((x) => [line(1, [x * 0.7, -0.1, 0], [x * 1.3, -0.6, 0]), line(1.4, [x * 1.3, -0.6, -0.45], [x * 1.3, -0.6, 0.45])]),
  ],
  education: [
    box(7, [-0.5, -0.7, 0.1], [0.85, 0.85, 0.85]), box(7, [0.5, -0.7, 0.1], [0.85, 0.85, 0.85]), box(7, [0, 0.25, 0.1], [0.85, 0.85, 0.85], true),
    line(1.5, [0, 0.68, 0.1], [0, 1.2, 0.1]), solid(3, [0, 1.35, 0.1], [0.17, 0.17, 0.17], 2, undefined, true),
  ],
} satisfies Record<string, Part[]>

export type ShapeName = keyof typeof SHAPES

/** Draws `count` points from a shape. The order is random, so any first part of the list is an even sample. */
export function sampleShape(name: ShapeName, count: number, seed = 11): ShapePoint[] {
  const random = seeded(seed)
  const parts: Part[] = SHAPES[name]
  const total = parts.reduce((sum, part) => sum + part.share, 0)
  const points: ShapePoint[] = []
  while (points.length < count) {
    let pick = random() * total
    const part = parts.find((p) => (pick -= p.share) < 0) ?? parts[0]!
    const point = part.make(random)
    if (point) points.push(point)
  }
  return points
}

const BY_CATEGORY: Record<string, ShapeName> = {
  'Delivery robot': 'delivery', 'Reception robot': 'reception', 'AI kiosk': 'kiosk', 'Security robot': 'security', 'Inspection robot': 'inspection',
  'Cleaning robot': 'cleaning', 'Disinfection robot': 'disinfection', Software: 'software', 'Telepresence robot': 'telepresence', Drone: 'drone', 'Education robot': 'education',
}
/** The illustration for a catalogue category. A new category gets the general one until a shape is added. */
export const shapeFor = (category: string): ShapeName => BY_CATEGORY[category] ?? 'software'
