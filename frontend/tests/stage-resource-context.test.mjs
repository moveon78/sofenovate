import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

import { partitionStageResources } from '../src/utils/stageResourceContext.mjs'


const learningContextSource = await readFile(
  new URL('../src/utils/learningContext.js', import.meta.url),
  'utf8'
)
const learningContext = await import(
  `data:text/javascript;base64,${Buffer.from(learningContextSource).toString('base64')}`
)


const resources = [
  { id: 31, title: '模块导入和使用', learning_status: 'active' },
  { id: 30, title: '函数定义', learning_status: 'completed' },
  { id: 29, title: 'Python 官方文档 - 函数', learning_status: 'active' },
  { id: 25, title: '历史函数讲义', learning_status: 'completed' }
]


test('canonical stage ids keep required lectures exact and ordered', () => {
  const result = partitionStageResources(resources, [30, 31])

  assert.deepEqual(result.required.map((item) => item.id), [30, 31])
  assert.deepEqual(result.otherOngoing.map((item) => item.id), [29])
  assert.deepEqual(result.otherCompleted.map((item) => item.id), [25])
})


test('completed required lectures are not duplicated in history', () => {
  const result = partitionStageResources(resources, [30])

  assert.deepEqual(result.required.map((item) => item.id), [30])
  assert.deepEqual(result.otherCompleted.map((item) => item.id), [25])
})


test('resource routes preserve the selected learning stage', () => {
  const target = learningContext.buildResourceRoute({
    pathId: 2,
    stageIndex: 2,
    subject: 'Python'
  })

  assert.equal(target.query.path_id, '2')
  assert.equal(target.query.stage_index, '2')
})
