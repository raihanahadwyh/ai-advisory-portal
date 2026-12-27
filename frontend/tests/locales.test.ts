import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { en } from '../app/locales/en.ts'
import { ms } from '../app/locales/ms.ts'
import { contact, pages } from '../app/locales/pages.ts'

const holes = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort()
const files = (folder: string): string[] =>
  readdirSync(folder, { withFileTypes: true }).flatMap((f) => (f.isDirectory() ? files(join(folder, f.name)) : join(folder, f.name)))

test('both languages have the same texts with the same values to fill in', () => {
  assert.deepEqual(Object.keys(ms).sort(), Object.keys(en).sort())
  for (const key of Object.keys(en) as (keyof typeof en)[]) {
    assert.ok(ms[key].trim() && en[key].trim(), key)
    assert.deepEqual(holes(ms[key]), holes(en[key]), key)
  }
})

test('the information pages have the same structure in both languages', () => {
  for (const page of Object.values(pages)) {
    const shape = (p: typeof page.en) => p.sections.map((s) => [s.text.length, s.list?.length ?? 0, holes(s.text.join())])
    assert.deepEqual(shape(page.ms), shape(page.en))
  }
  assert.deepEqual(Object.keys(contact.ms), Object.keys(contact.en))
})

test('no page or component writes its own words: they come from the dictionaries', () => {
  const allowed = new Set(['Terhad', 'Terbuka', 'MB', 'kg', 'PDF', 'Portal', 'and', 'or'])
  for (const file of files('app').filter((f) => f.endsWith('.vue'))) {
    const template = /<template>([\s\S]*)<\/template>/.exec(readFileSync(file, 'utf8'))?.[1] ?? ''
    const words = template.replace(/<!--[\s\S]*?-->/g, '').replace(/\{\{[\s\S]*?\}\}/g, ' ').replace(/<(?:"[^"]*"|[^">])*>/g, ' ').match(/[A-Za-z]{2,}/g) ?? []
    assert.deepEqual(words.filter((w) => !allowed.has(w)), [], file)
    assert.doesNotMatch(template, /\s(?:aria-label|placeholder|title|alt)="[^"]*[a-z]/, file)
  }
})
