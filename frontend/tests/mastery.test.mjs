import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

import {
  buildMasteryAssessmentRoute,
  deriveMasteryPrimaryAction,
  formatAssessmentErrorDetail,
  masteryStateMeta,
  getOrCreateMasteryAttemptKey,
  masteryAttemptStorageKey,
  pickNextLecture,
  resolveLearningNextStep,
  resourceEvidenceLabel,
  sortLecturesForStage
} from '../src/utils/mastery.mjs'

test('lecture prefetch and assessment page share one stable idempotency key', () => {
  const values = new Map()
  const storage = {
    getItem: (key) => values.get(key) || null,
    setItem: (key, value) => values.set(key, value)
  }
  const context = {
    userId: 3,
    pathId: 9,
    stageIndex: 1,
    assessmentType: 'exit_ticket',
    resourceId: 44
  }
  let sequence = 0
  const keyFactory = () => `key-${++sequence}`

  const prefetched = getOrCreateMasteryAttemptKey(context, { storage, keyFactory })
  const opened = getOrCreateMasteryAttemptKey(context, { storage, keyFactory })

  assert.equal(masteryAttemptStorageKey(context), 'mastery-attempt:3:9:1:exit_ticket:44')
  assert.equal(prefetched, 'key-1')
  assert.equal(opened, prefetched)
})

test('mastery states distinguish understanding from stable mastery', () => {
  assert.equal(masteryStateMeta('understood').label, '已理解')
  assert.equal(masteryStateMeta('provisional').label, '初步掌握')
  assert.equal(masteryStateMeta('stable').label, '稳定掌握')
  assert.equal(masteryStateMeta('needs_review').label, '需复习')
})

test('primary action follows diagnostic learning gate and completion evidence', () => {
  assert.equal(deriveMasteryPrimaryAction({ next_action: { type: 'diagnostic' } }).type, 'diagnostic')
  assert.equal(deriveMasteryPrimaryAction({ next_action: { type: 'stage_gate' } }).type, 'stage_gate')
  assert.equal(deriveMasteryPrimaryAction({ can_complete: true }).type, 'complete')
})

test('assessment route preserves explicit path stage and lecture identity', () => {
  const route = buildMasteryAssessmentRoute({
    pathId: 12,
    stageIndex: 2,
    assessmentType: 'exit_ticket',
    resourceId: 44,
    subject: 'Python',
    stageName: '函数基础'
  })

  assert.equal(route.path, '/practice-center')
  assert.equal(route.query.mode, 'mastery')
  assert.equal(route.query.path_id, '12')
  assert.equal(route.query.stage_index, '2')
  assert.equal(route.query.resource_id, '44')
})

test('finished reading is binary and still unverified until exit ticket', () => {
  assert.equal(resourceEvidenceLabel({ progress_percent: 100, understanding_status: 'not_verified' }), '已学完 · 待小测')
  assert.equal(resourceEvidenceLabel({ learning_status: 'completed', understanding_status: 'not_verified' }), '已学完 · 待小测')
  assert.equal(resourceEvidenceLabel({ progress_percent: 100, understanding_status: 'understood' }), '已理解')
  assert.equal(resourceEvidenceLabel({ understanding_status: 'skipped_by_diagnostic' }), '诊断已掌握')
  assert.equal(resourceEvidenceLabel({ progress_percent: 50 }), '待学习')
})

test('pickNextLecture prefers unfinished lectures over understood ones', () => {
  const next = pickNextLecture([
    { id: 1, understanding_status: 'understood' },
    { id: 2, understanding_status: 'not_verified', learning_status: 'active' },
    { id: 3, understanding_status: 'understood' }
  ])
  assert.equal(next.id, 2)
  assert.deepEqual(
    sortLecturesForStage([
      { id: 1, understanding_status: 'understood' },
      { id: 2, learning_status: 'active' }
    ]).map((item) => item.id),
    [2, 1]
  )
})

test('resolveLearningNextStep surfaces stage gate after lectures are done', () => {
  const step = resolveLearningNextStep(
    { next_action: { type: 'stage_gate', topic: '函数' }, resources: [] },
    { pathId: 9, stageIndex: 1, subject: 'Python' }
  )
  assert.equal(step.type, 'stage_gate')
  assert.equal(step.path_id, 9)
})

test('retryable question shortage shows a human message instead of object text', () => {
  assert.equal(
    formatAssessmentErrorDetail({
      code: 'assessment_questions_unavailable',
      message: '没有足够的知识点相关题目，本次不会生成掌握结论。请稍后重试出题。',
      retryable: true
    }),
    '没有足够的知识点相关题目，本次不会生成掌握结论。请稍后重试出题。'
  )
  assert.equal(formatAssessmentErrorDetail('普通错误'), '普通错误')
})

test('assessment request without a server response tells the learner to check the question service', () => {
  assert.equal(
    formatAssessmentErrorDetail({ request: {}, response: undefined }),
    '题目服务暂时不可用，请检查后端连接和 API 配置后重试。'
  )
})

test('mastery assessment only requires an answer and does not ask for confidence', () => {
  const component = readFileSync(
    new URL('../src/components/mastery/MasteryAssessmentPanel.vue', import.meta.url),
    'utf8'
  )
  const api = readFileSync(new URL('../src/api.js', import.meta.url), 'utf8')

  assert.doesNotMatch(component, /你对这个答案的信心|confidenceOptions|\.confidence/)
  assert.match(component, /第 \{\{ answers\[question\.id\]\.attemptCount \+ 1 \}\}\/2 次机会/)
  assert.match(component, /confirmAnswer\(question\)/)
  assert.match(component, /el-checkbox-group/)
  assert.match(component, /multiple_choice: '多选'/)
  assert.match(component, /true_false: '判断'/)
  assert.match(api, /recordStageAssessmentAnswer/)
})
