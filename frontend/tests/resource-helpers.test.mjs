import test from 'node:test'
import assert from 'node:assert/strict'
import {
  scoreResourcePriority,
  sortStageRequired,
  normalizeResourcePayload,
  typeMeta
} from '../src/utils/resourceHelpers.mjs'

test('sortStageRequired puts unfinished lectures before completed ones', () => {
  const sorted = sortStageRequired([
    { id: 1, learning_status: 'completed' },
    { id: 2, learning_status: 'active' },
    { id: 3, learning_status: 'completed', understanding_status: 'understood' },
    { id: 4, learning_status: 'completed', understanding_status: 'not_verified' }
  ])
  // unread → read-but-unverified → understood
  assert.deepEqual(sorted.map((item) => item.id), [2, 1, 4, 3])
})

test('scoreResourcePriority boosts topic match and in-progress', () => {
  const score = scoreResourcePriority(
    {
      title: '递归终止条件',
      topic: '递归',
      subject: 'Python',
      learning_status: 'in_progress',
      resource_type: 'lecture_doc'
    },
    { focusTopic: '递归', focusSubject: 'Python' }
  )
  assert.ok(score >= 100)
})

test('normalizeResourcePayload unwraps structured JSON content', () => {
  const payload = normalizeResourcePayload({
    content: JSON.stringify({
      type: 'code_example',
      title: '列表推导',
      content: 'print(1)',
      difficulty: 'easy'
    })
  })
  assert.equal(payload.resource_type, 'code_example')
  assert.equal(payload.title, '列表推导')
  assert.equal(payload.content, 'print(1)')
})

test('presentation resources preserve slide JSON for the inline preview', () => {
  const payload = normalizeResourcePayload({
    resource_type: 'presentation_deck',
    content: JSON.stringify({
      title: '函数课件',
      slides: [{ title: '函数定义', bullets: ['输入', '输出'] }]
    })
  })

  assert.deepEqual(JSON.parse(payload.content).slides, [{ title: '函数定义', bullets: ['输入', '输出'] }])
  assert.match(payload.content_preview, /函数定义/)
})

test('lecture resources unwrap fenced JSON arrays into readable Markdown', () => {
  const payload = normalizeResourcePayload({
    resource_type: 'lecture_doc',
    content: '```json\n{"type":"lecture_doc","title":"极限","content":["极限描述趋近趋势。","左右极限必须一致。"]}\n```'
  })

  assert.equal(payload.title, '极限')
  assert.match(payload.content, /^## 核心内容/)
  assert.match(payload.content, /- 极限描述趋近趋势。/)
  assert.doesNotMatch(payload.content, /```json|"content"/)
})

test('lecture resources turn bare JSON arrays into Markdown', () => {
  const payload = normalizeResourcePayload({
    resource_type: 'lecture_doc',
    content: JSON.stringify(['定义', '例题'])
  })

  assert.equal(payload.content, '## 核心内容\n\n- 定义\n- 例题')
})

test('truncated legacy lecture JSON salvages complete content items', () => {
  const payload = normalizeResourcePayload({
    resource_type: 'lecture_doc',
    content: '```json\n{"type":"lecture_doc","content":["第一条完整内容。","第二条完整内容。",'
  })

  assert.match(payload.content, /^## 核心内容/)
  assert.match(payload.content, /第一条完整内容。/)
  assert.doesNotMatch(payload.content, /```json|"type"/)
})

test('typeMeta falls back gracefully', () => {
  assert.equal(typeMeta('mind_map').label, '思维导图')
  assert.equal(typeMeta('unknown_type').label, 'unknown_type')
})
