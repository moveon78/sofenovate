import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

const helperUrl = new URL('../src/utils/pathGeneration.mjs', import.meta.url)
const learningContextUrl = new URL('../src/utils/learningContext.js', import.meta.url)
const apiUrl = new URL('../src/api.js', import.meta.url)
const homeUrl = new URL('../src/views/Home.vue', import.meta.url)
const appLayoutUrl = new URL('../src/layouts/AppLayout.vue', import.meta.url)
const progressComponentUrl = new URL('../src/components/PathGenerationProgress.vue', import.meta.url)

async function importOptional(url) {
  try {
    return await import(url)
  } catch (error) {
    if (error?.code === 'ERR_MODULE_NOT_FOUND') return {}
    throw error
  }
}

const {
  PATH_GENERATION_PHASES,
  createPathGenerationState,
  advancePathGeneration,
  failPathGeneration,
  shouldUseLegacyLearningContext,
  buildLegacyLearningContext
} = await importOptional(helperUrl)

test('path generation phases expose honest stage progress through completion', () => {
  assert.deepEqual(
    PATH_GENERATION_PHASES.map(({ key, progress }) => [key, progress]),
    [
      ['profile', 15],
      ['stats', 30],
      ['planning', 60],
      ['switching', 90],
      ['complete', 100]
    ]
  )

  let state = createPathGenerationState()
  state = advancePathGeneration(state, 'profile')
  assert.equal(state.status, 'running')
  assert.equal(state.progress, 15)
  assert.equal(state.steps[0].status, 'running')

  state = advancePathGeneration(state, 'planning', { progress: 75 })
  assert.equal(state.progress, 75)
  assert.deepEqual(state.steps.map(step => step.status), ['completed', 'completed', 'running', 'pending', 'pending'])

  state = advancePathGeneration(state, 'complete')
  assert.equal(state.status, 'completed')
  assert.equal(state.progress, 100)
  assert.ok(state.steps.every(step => step.status === 'completed'))
})

test('failed generation preserves its phase and returns a useful retry message', () => {
  const running = advancePathGeneration(createPathGenerationState(), 'planning')
  const failed = failPathGeneration(running, {
    response: { status: 429, data: { detail: 'quota exhausted' } }
  })

  assert.equal(failed.status, 'failed')
  assert.equal(failed.phase, 'planning')
  assert.equal(failed.steps[2].status, 'failed')
  assert.match(failed.error.message, /AI 服务暂时繁忙/)
  assert.equal(failed.error.phaseLabel, 'AI 规划路径')
})

test('legacy context fallback is restricted to a missing-route Not Found response', () => {
  assert.equal(shouldUseLegacyLearningContext({ response: { status: 404, data: { detail: 'Not Found' } } }), true)
  assert.equal(shouldUseLegacyLearningContext({ response: { status: 404, data: { detail: '用户不存在' } } }), false)
  assert.equal(shouldUseLegacyLearningContext({ response: { status: 404, data: { detail: '路径不存在' } } }), false)
  assert.equal(shouldUseLegacyLearningContext({ response: { status: 500, data: { detail: 'Not Found' } } }), false)
})

test('legacy context selects the requested path and merges path and subject options', () => {
  const paths = [
    { id: 9, subject: '英语', title: '英语路径', status: 'active' },
    { id: 7, subject: '数学', title: '数学路径', status: 'active' }
  ]
  const context = buildLegacyLearningContext(
    { paths },
    { subjects: ['Python', '英语'] },
    { subject: '数学', path_id: '7' }
  )

  assert.equal(context.active_subject, '数学')
  assert.equal(context.active_path_id, 7)
  assert.equal(context.current_path, paths[1])
  assert.deepEqual(context.available_subjects, [
    { subject: '英语', path_id: 9, title: '英语路径', status: 'active' },
    { subject: '数学', path_id: 7, title: '数学路径', status: 'active' },
    { subject: 'Python', path_id: null, title: null, status: null }
  ])
})

test('learning path helper reports real request boundaries without breaking old callers', async () => {
  const source = await readFile(learningContextUrl, 'utf8')
  assert.match(source, /planLearningPathForUser\(api,\s*userId,\s*subject,\s*\{\s*onProgress\s*\}\s*=\s*\{\}\)/)
  assert.match(source, /onProgress\?\.\(\{[\s\S]*phase:\s*['"]profile['"]/)
  assert.match(source, /onProgress\?\.\(\{[\s\S]*phase:\s*['"]stats['"]/)
  assert.match(source, /onProgress\?\.\(\{[\s\S]*phase:\s*['"]planning['"]/)
})

test('api learning context requests are silent and include exact legacy fallback guards', async () => {
  const source = await readFile(apiUrl, 'utf8')
  assert.match(source, /getLearningContext[\s\S]*withSilentError/)
  assert.match(source, /updateLearningContext[\s\S]*withSilentError/)
  assert.match(source, /shouldUseLegacyLearningContext/)
  assert.match(source, /buildLegacyLearningContext/)
})

test('Home and AppLayout render persistent progress and retry generation failures', async () => {
  const [home, layout] = await Promise.all([
    readFile(homeUrl, 'utf8'),
    readFile(appLayoutUrl, 'utf8')
  ])

  for (const source of [home, layout]) {
    assert.match(source, /PathGenerationProgress/)
    assert.match(source, /generationState/)
    assert.match(source, /advancePathGeneration/)
    assert.match(source, /failPathGeneration/)
    assert.match(source, /@retry=/)
  }
  const progressComponent = await readFile(progressComponentUrl, 'utf8')
  assert.match(progressComponent, /重新生成|重试生成/)
  assert.doesNotMatch(layout, /selectedSubject\.value\s*=\s*previousSubject\.value[\s\S]{0,120}生成失败/)
})

test('current subject selectors display subject names instead of path titles', async () => {
  const layout = await readFile(appLayoutUrl, 'utf8')

  assert.doesNotMatch(layout, /:label="item\.title\s*\|\|\s*item\.subject"/)
  assert.equal((layout.match(/:label="item\.subject"/g) || []).length, 4)
})
