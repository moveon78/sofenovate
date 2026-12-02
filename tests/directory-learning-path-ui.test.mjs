import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'

const apiSource = fs.readFileSync(new URL('../frontend/src/api.js', import.meta.url), 'utf8')
const hubSource = fs.readFileSync(new URL('../frontend/src/views/LearningHub.vue', import.meta.url), 'utf8')
const directorySource = fs.readFileSync(new URL('../frontend/src/views/DirectoryLearningPath.vue', import.meta.url), 'utf8')

test('directory learning path exposes task and ordering endpoints', () => {
  for (const endpoint of [
    'getDirectoryLearningPath',
    'reorderLearningPathStages',
    'createLearningPathTask',
    'updateLearningPathTask',
    'deleteLearningPathTask'
  ]) assert.match(apiSource, new RegExp(endpoint))
})

test('learning hub keeps the existing path view and activates directory mode only for a bank id', () => {
  assert.match(hubSource, /DirectoryLearningPath/)
  assert.match(hubSource, /route\.query\.bank_id/)
  assert.match(hubSource, /LearningPlanView/)
})

test('directory route view supports parent outlines and task management', () => {
  for (const feature of ['is_parent_outline', 'moveStage', 'addTask', 'updateTask', 'removeTask']) {
    assert.match(directorySource, new RegExp(feature))
  }
})
