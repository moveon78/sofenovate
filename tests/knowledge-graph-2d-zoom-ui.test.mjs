import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'

const source = fs.readFileSync(
  new URL('../frontend/src/components/KnowledgeGraph2D.vue', import.meta.url),
  'utf8'
)

test('2D knowledge graph provides visible zoom and fit controls', () => {
  assert.match(source, /class="graph2d-controls"/)
  assert.match(source, /@click="zoomOut"/)
  assert.match(source, /@click="fitGraph"/)
  assert.match(source, /@click="zoomIn"/)
  assert.match(source, /function zoomIn\(/)
  assert.match(source, /function zoomOut\(/)
  assert.match(source, /function fitGraph\(/)
})

test('2D knowledge graph scales a scrollable scene instead of clipping its SVG', () => {
  assert.match(source, /ref="graphScroll"/)
  assert.match(source, /class="graph2d-scene"/)
  assert.match(source, /:style="sceneStyle"/)
  assert.match(source, /:style="svgStyle"/)
  assert.match(source, /overflow:\s*auto/)
})
