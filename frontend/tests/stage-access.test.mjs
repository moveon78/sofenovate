import test from 'node:test'
import assert from 'node:assert/strict'


const policy = await import('../src/utils/stageAccess.mjs').catch(() => ({}))


test('future stages are visible but inaccessible', () => {
  assert.equal(typeof policy.canAccessStage, 'function')
  assert.equal(policy.canAccessStage(3, 2), false)
  assert.equal(policy.canAccessStage(2, 2), true)
  assert.equal(policy.canAccessStage(1, 2), true)
})

test('future route selections fall back to current stage', () => {
  assert.equal(typeof policy.normalizeAccessibleStageIndex, 'function')
  assert.equal(policy.normalizeAccessibleStageIndex(5, 2, 5), 2)
  assert.equal(policy.normalizeAccessibleStageIndex(1, 2, 5), 1)
  assert.equal(policy.normalizeAccessibleStageIndex(0, 2, 5), 2)
})

test('only the current stage can prepare lectures', () => {
  assert.equal(typeof policy.shouldPrepareStage, 'function')
  assert.equal(policy.shouldPrepareStage(2, 2), true)
  assert.equal(policy.shouldPrepareStage(1, 2), false)
  assert.equal(policy.shouldPrepareStage(3, 2), false)
})

test('current stage auto prepares its planned lecture pack before diagnostic', () => {
  assert.equal(typeof policy.shouldAutoPrepareStage, 'function')
  assert.equal(
    policy.shouldAutoPrepareStage(
      {
        completion: { required_lectures: 4 },
        resources: [],
        assessment_summary: { diagnostic: { status: 'not_started' } }
      },
      1,
      1
    ),
    true
  )
})

test('auto prepare stops once the planned lecture pack is ready', () => {
  const progress = {
    completion: { required_lectures: 3 },
    resources: [{ id: 1 }, { id: 2 }, { id: 3 }]
  }
  assert.equal(policy.shouldAutoPrepareStage(progress, 2, 2), false)
  assert.equal(policy.shouldAutoPrepareStage({ ...progress, resources: [] }, 1, 2), false)
})

test('stage-bound resource pages never ask the learner to generate lectures', () => {
  assert.equal(policy.shouldShowManualResourceGenerator(true), false)
  assert.equal(policy.shouldShowManualResourceGenerator(false), true)
})
