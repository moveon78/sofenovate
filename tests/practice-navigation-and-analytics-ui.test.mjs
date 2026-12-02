import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'

const analyticsSource = fs.readFileSync(new URL('../frontend/src/views/LearningAnalytics.vue', import.meta.url), 'utf8')
const bankSource = fs.readFileSync(new URL('../frontend/src/views/QuestionBank.vue', import.meta.url), 'utf8')
const wrongSource = fs.readFileSync(new URL('../frontend/src/views/WrongQuestions.vue', import.meta.url), 'utf8')
const reviewSource = fs.readFileSync(new URL('../frontend/src/views/ReviewSession.vue', import.meta.url), 'utf8')
const historySource = fs.readFileSync(new URL('../frontend/src/views/History.vue', import.meta.url), 'utf8')
const practiceCenterSource = fs.readFileSync(new URL('../frontend/src/views/PracticeCenter.vue', import.meta.url), 'utf8')
const practiceSource = fs.readFileSync(new URL('../frontend/src/views/Practice.vue', import.meta.url), 'utf8')
const recommendationsSource = fs.readFileSync(new URL('../frontend/src/views/Recommendations.vue', import.meta.url), 'utf8')

test('learning analytics restores daily practice and accuracy trend lines', () => {
  assert.match(analyticsSource, /练习数量与正确率/)
  assert.match(analyticsSource, /analytics\.trend\.length/)
  assert.match(analyticsSource, /const practicePoints = computed/)
  assert.match(analyticsSource, /const accuracyPoints = computed/)
  assert.match(analyticsSource, /function makePoints/)
  assert.match(analyticsSource, /class="analytics-chart"/)
})

test('custom question banks expose a clickable breadcrumb based on the tree path', () => {
  assert.match(bankSource, /const bankNodeIndex = computed/)
  assert.match(bankSource, /const bankBreadcrumb = computed/)
  assert.match(bankSource, /class="bank-breadcrumb"/)
  assert.match(bankSource, /@click="selectCustomBank\(null\)"/)
  assert.match(bankSource, /v-for="node in bankBreadcrumb"/)
})

test('custom question banks restore rename, recycle-bin and question-moving management', () => {
  assert.match(bankSource, /renameSelectedBank/)
  assert.match(bankSource, /openQuestionBankTrash/)
  assert.match(bankSource, /restoreQuestionBank/)
  assert.match(bankSource, /openMoveQuestion/)
  assert.match(bankSource, /moveQuestionToBank/)
})

test('custom directory selection is forwarded as an active question-bank filter', () => {
  assert.match(bankSource, /if \(bankScope\.value === 'custom' && selectedBankNode\.value\?\.id\)/)
  assert.doesNotMatch(bankSource, /selectedBankNode\.value\?\.node_type === 'bank'\) \{\s*params\.question_bank_id/)
})

test('wrong-question and review screens retain learning classifications', () => {
  for (const label of ['题库路径', '知识点', '题型', '掌握状态']) {
    assert.match(wrongSource, new RegExp(label))
  }
  assert.match(wrongSource, /加入复盘/)
  assert.match(reviewSource, /sourceLabel/)
  assert.match(reviewSource, /题目复盘/)
  assert.match(reviewSource, /知识卡片复盘/)
})

test('practice center review tab restores categorized review tasks', () => {
  assert.match(historySource, /今日待复盘/)
  assert.match(historySource, /const reviewScopes = \[/)
  assert.match(historySource, /getReviewTasks/)
  assert.match(historySource, /key: 'overdue'/)
  assert.match(historySource, /router\.push\(`\/review-session\/\$\{task\.id\}`\)/)
})

test('review tabs ignore a late response from the previously selected scope', () => {
  assert.match(historySource, /let reviewRequestId = 0/)
  assert.match(historySource, /const requestId = \+\+reviewRequestId/)
  assert.match(historySource, /if \(requestId !== reviewRequestId\) return/)
})

test('practice center exposes the review directory instead of hiding it behind answer-history wording', () => {
  assert.match(practiceCenterSource, /\{ key: 'history', label: '复盘' \}/)
  assert.match(practiceCenterSource, /if \(queryTab === 'history'\) return 'history'/)
})

test('question follow-up entry stays readable and every question source returns to its practice-center tab', () => {
  assert.match(practiceSource, /打开追问/)
  assert.match(practiceSource, /class="followup-open-button"/)
  assert.match(practiceSource, /function returnToPracticeCenter/)
  assert.match(practiceSource, /return_to/)
  assert.match(practiceSource, /返回练习中心/)
  assert.match(bankSource, /return_to: route\.query\.tab === 'all' \? 'all' : 'bank'/)
  assert.match(wrongSource, /return_to: 'wrong'/)
  assert.match(recommendationsSource, /return_to: 'bank'/)
  assert.match(reviewSource, /返回练习中心/)
  assert.match(reviewSource, /tab: 'history'/)
})

test('completed practice is restored after returning from knowledge exploration and moved out of recommendations', () => {
  assert.match(practiceSource, /const recordId = typeof route\.query\.record_id === 'string' \? route\.query\.record_id : ''/)
  assert.match(practiceSource, /await api\.getPracticeRecord\(recordId, user\.value\.id\)/)
  assert.match(practiceSource, /submitted\.value = true/)
  assert.doesNotMatch(practiceSource, /skip: Math\.floor\(Math\.random\(\) \* 10\)/)
  assert.match(practiceSource, /exclude_completed: true/)
  assert.match(bankSource, /params\.user_id = user\.value\.id/)
  assert.match(bankSource, /params\.exclude_completed = route\.query\.tab !== 'all'/)
})

test('history follow-up action stays visible inside the narrow fixed table column', () => {
  assert.match(historySource, /<el-table-column label="操作" width="188" fixed="right">/)
  assert.match(historySource, /class="history-followup-button" @click="openFollowup\(row\)"/)
  assert.match(historySource, /\.history-followup-button\s*\{/)
  assert.match(historySource, /background:\s*var\(--brand-600\)/)
  assert.doesNotMatch(historySource, /type="primary" plain @click="openFollowup\(row\)"/)
})
