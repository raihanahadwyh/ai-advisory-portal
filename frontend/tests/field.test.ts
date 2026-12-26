import assert from 'node:assert/strict'
import { test } from 'node:test'
import { configFor } from '../app/particles/config.ts'
import { createField, linkNearby } from '../app/particles/field.ts'

const config = configFor(1440)
const field = createField(config)
const length = (positions: Float32Array, a: number, b: number) =>
  Math.hypot(...[0, 1, 2].map((axis) => positions[a * 3 + axis]! - positions[b * 3 + axis]!))

test('smaller screens get fewer particles', () => {
  assert.ok(configFor(390).count < configFor(820).count)
  assert.ok(configFor(820).count < configFor(1440).count)
})

test('the same seed gives the same network', () => {
  assert.deepEqual(createField(config).positions, field.positions)
  assert.ok(field.positions.every(Number.isFinite))
})

test('links are short, limited and not repeated', () => {
  const uses = new Map<number, number>()
  const pairs = new Set<string>()
  for (let i = 0; i < field.links.length; i += 2) {
    const [a, b] = [field.links[i]!, field.links[i + 1]!]
    assert.ok(a < field.nodes && b < field.nodes && a !== b)
    assert.ok(length(field.positions, a, b) < config.connectionDistance)
    pairs.add(`${Math.min(a, b)}-${Math.max(a, b)}`)
    for (const node of [a, b]) uses.set(node, (uses.get(node) ?? 0) + 1)
  }
  assert.equal(pairs.size, field.links.length / 2)
  assert.ok(Math.max(...uses.values()) <= config.maxConnections)
  assert.ok(pairs.size > 1000)
})

test('the box search finds every pair that comparing all nodes would', () => {
  const nodes = 400
  let expected = 0
  for (let a = 0; a < nodes; a++) for (let b = a + 1; b < nodes; b++) if (length(field.positions, a, b) < 2) expected++
  assert.equal(linkNearby(field.positions, nodes, 2, 255).length / 2, expected)
})
