import assert from 'node:assert/strict'
import { test } from 'node:test'
import { configFor } from '../app/particles/config.ts'
import { createField, linkNearby } from '../app/particles/field.ts'
import { sampleShape, shapeFor } from '../app/particles/shapes.ts'
import { FIRST_MOMENT, LOOP_SECONDS, momentAt, STILL_MOMENT } from '../app/particles/timeline.ts'

const config = configFor(1440)
const field = createField(config)
const length = (positions: Float32Array, a: number, b: number) =>
  Math.hypot(...[0, 1, 2].map((axis) => positions[a * 3 + axis]! - positions[b * 3 + axis]!))

test('smaller screens get fewer particles', () => {
  assert.ok(configFor(390).count < configFor(820).count)
  assert.ok(configFor(820).count < configFor(1440).count)
})

test('every particle has a place in all four stages, the same on each visit', () => {
  const again = createField(config)
  for (const stage of ['field', 'network', 'dispersed', 'robot'] as const) {
    assert.equal(field[stage].length, config.count * 3)
    assert.ok(field[stage].every(Number.isFinite))
    assert.deepEqual(again[stage], field[stage])
  }
})

test('the robot is made from the expected share of particles', () => {
  const members = field.traits.filter((_, i) => i % 4 === 2).reduce((sum, v) => sum + v, 0)
  assert.ok(Math.abs(members / config.count - config.robotShare) < 0.02)
})

test('links are short, limited and not repeated', () => {
  const uses = new Map<number, number>()
  const pairs = new Set<string>()
  for (let i = 0; i < field.links.length; i += 2) {
    const [a, b] = [field.links[i]!, field.links[i + 1]!]
    assert.ok(a < field.nodes && b < field.nodes && a !== b)
    assert.ok(length(field.network, a, b) < config.connectionDistance)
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
  for (let a = 0; a < nodes; a++) for (let b = a + 1; b < nodes; b++) if (length(field.network, a, b) < 2) expected++
  assert.equal(linkNearby(field.network, nodes, 2, 255).length / 2, expected)
})

test('the story never jumps, and closes its loop', () => {
  let before = momentAt(0)
  assert.equal(before.from, 'field')
  for (let t = 0.05; t < LOOP_SECONDS * 2; t += 0.05) {
    const now = momentAt(t)
    // A new step may only begin from where the last one ended.
    if (now.to !== before.to) {
      assert.equal(now.from, before.to)
      assert.ok(before.progress > 0.99 && now.progress < 0.02)
    }
    assert.ok(Math.abs(now.links - before.links) < 0.06, `links jump at ${t}`)
    before = now
  }
  const soon = momentAt(FIRST_MOMENT + 7.5)
  assert.deepEqual([momentAt(FIRST_MOMENT).to, soon.to, soon.progress], ['field', 'robot', 1]) // a visitor sees it soon
  assert.deepEqual([momentAt(STILL_MOMENT).to, momentAt(STILL_MOMENT).progress], ['robot', 1])
})

test('every shape can be drawn, and unknown categories get a general one', () => {
  for (const name of ['robot', 'documents', 'delivery', 'drone', 'software'] as const) assert.equal(sampleShape(name, 300).length, 300)
  assert.equal(shapeFor('Drone'), 'drone')
  assert.equal(shapeFor('Something new'), 'software')
})
