import test from 'node:test'
import assert from 'node:assert/strict'

import { jobPresentation, isKnowledgeJobActive, stageIndex } from '../src/utils/knowledgeJobs.mjs'


test('maps vectorizing to a stable visible progress state', () => {
  assert.deepEqual(jobPresentation({ stage: 'vectorizing', progress: 52 }), {
    label: '正在构建向量索引',
    progress: 52,
    tone: 'processing',
    retryable: false
  })
})

test('failed job exposes retry only when backend permits it', () => {
  assert.equal(jobPresentation({ stage: 'failed', retryable: true }).retryable, true)
  assert.equal(jobPresentation({ stage: 'failed', retryable: false }).retryable, false)
})

test('ready and failed jobs stop polling while active stages continue', () => {
  assert.equal(isKnowledgeJobActive({ stage: 'analyzing' }), true)
  assert.equal(isKnowledgeJobActive({ stage: 'ready' }), false)
  assert.equal(isKnowledgeJobActive({ stage: 'failed' }), false)
})

test('stage index is stable for timeline rendering', () => {
  assert.equal(stageIndex('queued'), 0)
  assert.equal(stageIndex('generating_graph'), 10)
  assert.equal(stageIndex('unknown'), 0)
})

test('awaiting subject confirmation is visible but stops polling', () => {
  assert.deepEqual(jobPresentation({ stage: 'awaiting_subject_confirmation', progress: 48 }), {
    label: '等待确认科目', progress: 48, tone: 'attention', retryable: false
  })
  assert.equal(isKnowledgeJobActive({
    stage: 'awaiting_subject_confirmation', status: 'awaiting_input'
  }), false)
})
