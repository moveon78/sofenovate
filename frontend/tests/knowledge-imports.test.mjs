import test from 'node:test'
import assert from 'node:assert/strict'

import { validateKnowledgeBatch } from '../src/utils/knowledgeImports.mjs'


test('accepts up to ten supported files and reports each rejection', () => {
  const valid = Array.from({ length: 10 }, (_, index) => ({
    name: `lesson-${index}.pdf`, size: 1024
  }))
  assert.equal(validateKnowledgeBatch(valid).accepted.length, 10)
  const result = validateKnowledgeBatch([
    ...valid,
    { name: 'too-many.pdf', size: 1024 },
    { name: 'unsafe.exe', size: 10 }
  ])
  assert.equal(result.accepted.length, 10)
  assert.equal(result.rejected.length, 2)
})


test('rejects empty and oversized files independently', () => {
  const result = validateKnowledgeBatch([
    { name: 'empty.pdf', size: 0 },
    { name: 'huge.docx', size: 21 * 1024 * 1024 },
    { name: 'ok.pptx', size: 1200 }
  ])
  assert.deepEqual(result.accepted.map((file) => file.name), ['ok.pptx'])
  assert.equal(result.rejected.length, 2)
})
