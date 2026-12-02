import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'

const source = fs.readFileSync(
  new URL('../frontend/src/views/KnowledgeGraph.vue', import.meta.url),
  'utf8'
)

test('3D graph node details use the knowledge search request schema', () => {
  const handler = source.match(/async function handleNodeSelect\(node\)\s*\{([\s\S]*?)\n\}/)
  assert.ok(handler, 'node-selection handler should exist')
  assert.match(handler[1], /query:\s*node\.label/)
  assert.match(handler[1], /top_n:\s*3/)
  assert.match(handler[1], /item\.citation\?\.source_key/)
  assert.doesNotMatch(handler[1], /\bq:\s*node\.label/)
  assert.doesNotMatch(handler[1], /\blimit:\s*3/)
})

test('node insight cards label API search results with their source file', () => {
  assert.match(source, /item\.citation\?\.file_name/)
})
