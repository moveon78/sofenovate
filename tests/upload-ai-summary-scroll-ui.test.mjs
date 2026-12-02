import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'

const source = fs.readFileSync(
  new URL('../frontend/src/components/knowledge/DocumentDetail.vue', import.meta.url),
  'utf8'
)
const workspaceSource = fs.readFileSync(
  new URL('../frontend/src/views/KnowledgeWorkspace.vue', import.meta.url),
  'utf8'
)

test('AI summary keeps a dedicated scroll area for long upload summaries', () => {
  assert.match(source, /class="summary-content"/)
  assert.match(source, /\.summary-content\s*\{[\s\S]*?overflow-y:\s*auto/)
  assert.match(source, /max-height:\s*clamp\(140px, 20vh, 220px\)/)
})

test('upload workbench keeps the detail pane scrollable when the summary exceeds its row', () => {
  assert.match(workspaceSource, /\.workbench-main > :deep\(\.detail\)\s*\{[\s\S]*?overflow-y:\s*auto/)
  assert.match(workspaceSource, /\.workbench-main > :deep\(\.detail\)\s*\{[\s\S]*?scrollbar-gutter:\s*stable/)
})
