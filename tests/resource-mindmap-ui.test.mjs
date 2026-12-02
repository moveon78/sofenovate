import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'

const source = fs.readFileSync(
  new URL('../frontend/src/components/resources/ResourceDetailDialog.vue', import.meta.url),
  'utf8'
)

test('mind-map preview starts compact and retains a restrained zoom range', () => {
  assert.match(source, /const mindMapZoom = ref\(0\.9\)/)
  assert.match(source, /Math\.max\(0\.65, Math\.min\(1\.5,/)
  assert.match(source, /function resetMindMapZoom\(\)\s*\{\s*mindMapZoom\.value = 0\.9/s)
})

test('mind-map preview uses a centered responsive canvas instead of forcing an oversized svg', () => {
  assert.match(source, /class="mermaid-shell mindmap-canvas"/)
  assert.match(source, /min-height:\s*360px/)
  assert.match(source, /width:\s*clamp\(720px, 78vw, 1080px\)/)
  assert.doesNotMatch(source, /min-width:\s*1160px/)
})
