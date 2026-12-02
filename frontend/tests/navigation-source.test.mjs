import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const source = readFileSync(new URL('../src/layouts/AppLayout.vue', import.meta.url), 'utf8')

test('resources is the fourth primary navigation item and is not duplicated in more', () => {
  const primary = source.match(/const primaryNavItems = \[(.*?)\n\]/s)?.[1] || ''
  const more = source.match(/const moreNavItems = \[(.*?)\n\]/s)?.[1] || ''
  const paths = [...primary.matchAll(/path: '([^']+)'/g)].map((match) => match[1])

  assert.equal(paths[3], '/resources')
  assert.equal(more.includes("path: '/resources'"), false)
})
