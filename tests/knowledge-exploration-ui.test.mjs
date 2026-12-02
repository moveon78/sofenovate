import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const rootUrl = new URL('../', import.meta.url)

test('knowledge exploration is reachable from the authenticated router', async () => {
  const router = await readFile(new URL('frontend/src/router/index.js', rootUrl), 'utf8')
  assert.match(router, /KnowledgeExploration/)
  assert.match(router, /path:\s*['"]\/knowledge-exploration\/:questionId['"]/) 
  assert.match(router, /bare:\s*true/)
})

test('frontend API exposes knowledge card tree actions', async () => {
  const api = await readFile(new URL('frontend/src/api.js', rootUrl), 'utf8')
  for (const method of [
    'getKnowledgeTree',
    'createKnowledgeCard',
    'getKnowledgeCard',
    'getKnowledgeCardMessages',
    'knowledgeCardStream',
    'deleteKnowledgeCard'
  ]) {
    assert.match(api, new RegExp(`${method}\\s*:`))
  }
})

test('frontend API exposes persisted learning diagnostics and practice-record restore', async () => {
  const api = await readFile(new URL('frontend/src/api.js', rootUrl), 'utf8')
  for (const method of [
    'getPracticeRecord',
    'getLearningAnalytics',
    'getLearningDiagnosis',
    'generateLearningDiagnosis'
  ]) {
    assert.match(api, new RegExp(`${method}\\s*:`))
  }
})

test('question follow-up can create an exploration branch from selected chat text', async () => {
  const dialog = await readFile(new URL('frontend/src/components/QuestionFollowupDialog.vue', rootUrl), 'utf8')
  assert.match(dialog, /@mouseup="captureSelectedText\(msg\.content, index\)"/)
  assert.match(dialog, /const selectionBranch = ref\(null\)/)
  assert.match(dialog, /function captureSelectedText\(messageContent, index\)/)
  assert.match(dialog, /function createSelectedBranch\(\)/)
  assert.match(dialog, /source_message_id: index \+ 1/)
})

test('knowledge exploration chat can branch from selected message text', async () => {
  const page = await readFile(new URL('frontend/src/views/KnowledgeExploration.vue', rootUrl), 'utf8')
  assert.match(page, /v-for="\(message, index\) in messages"/)
  assert.match(page, /@mouseup="captureSelectedBranch\(message, index\)"/)
  assert.match(page, /const selectionBranch = ref\(null\)/)
  assert.match(page, /function captureSelectedBranch\(message, index\)/)
  assert.match(page, /function createSelectedChildBranch\(\)/)
  assert.match(page, /source_message_id: selection\?\.sequence \|\| selection\?\.id \|\| null/)
})

test('merged tutor and question follow-up preserve the reader position during AI replies', async () => {
  const [tutor, followup] = await Promise.all([
    readFile(new URL('frontend/src/views/AITutor.vue', rootUrl), 'utf8'),
    readFile(new URL('frontend/src/components/QuestionFollowupDialog.vue', rootUrl), 'utf8')
  ])
  for (const source of [tutor, followup]) {
    assert.match(source, /const followLatest = ref\(true\)/)
    assert.match(source, /clientHeight <= 72/)
    assert.match(source, /scrollToLatest/)
  }
  assert.match(tutor, /@scroll="handleChatScroll"/)
  assert.match(followup, /@scroll="handleMessageScroll"/)
})

test('merged tutor exposes source-compatible actions beside each completed AI answer', async () => {
  const tutor = await readFile(new URL('frontend/src/views/AITutor.vue', rootUrl), 'utf8')
  for (const handler of [
    'copyAssistantMessage(msg)',
    'regenerateAssistantMessage(index)',
    'focusAssistantFollowup(msg)',
    'addAssistantMessageToReview(msg)',
    'createKnowledgeCard'
  ]) assert.match(tutor, new RegExp(handler.replace(/[()]/g, '\\$&')))
})

test('source review-session links remain compatible with the merged focused review page', async () => {
  const router = await readFile(new URL('frontend/src/router/index.js', rootUrl), 'utf8')
  assert.match(router, /path:\s*'\/review\/:taskId'/)
  assert.match(router, /\/review-session\/\$\{to\.params\.taskId\}/)
})

test('merged tutor restores compact learning collaboration from source learning signals', async () => {
  const tutor = await readFile(new URL('frontend/src/views/AITutor.vue', rootUrl), 'utf8')
  assert.match(tutor, /const learningSnapshot = ref\(/)
  assert.match(tutor, /Promise\.allSettled\(/)
  assert.match(tutor, /api\.getLearningAnalytics\(/)
  assert.match(tutor, /api\.getLearningDiagnosis\(/)
  assert.match(tutor, /api\.getWrongQuestions\(/)
  assert.match(tutor, /const collaborationActions = computed\(/)
  assert.match(tutor, /开始专项练习/)
  assert.match(tutor, /查看今日复盘/)
})
