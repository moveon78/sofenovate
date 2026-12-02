import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'

const source = fs.readFileSync(new URL('../frontend/src/views/LearningPlanView.vue', import.meta.url), 'utf8')

test('learning path stage uses a wide content column with one compact next-task panel', () => {
  assert.match(source, /class="stage-layout"/)
  assert.match(source, /class="current-task-panel card"/)
  assert.match(source, /grid-template-columns:\s*minmax\(0, 1fr\) minmax\(280px, 340px\)/)
  assert.doesNotMatch(source, /max-width:\s*820px/)
})

test('learning path turns stage requirements into actionable tasks and collapses secondary details', () => {
  assert.match(source, /class="stage-task-list"/)
  assert.match(source, /runTaskAction\(item\)/)
  assert.match(source, /visibleTopicTags/)
  assert.match(source, /showCompletedLectures/)
  assert.match(source, /stageNavigationHint\(stage\)/)
})

test('learning path groups stage questions with question-bank breadcrumbs and direct practice entry', () => {
  assert.match(source, /题库内容分类/)
  assert.match(source, /class="practice-catalog"/)
  assert.match(source, /class="bank-breadcrumb"/)
  assert.match(source, /practice_catalog/)
  assert.match(source, /openPracticeGroup\(group\)/)
})
