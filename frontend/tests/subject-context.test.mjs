import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

const subjectContextUrl = new URL('../src/utils/subjectContext.mjs', import.meta.url)
const composableUrl = new URL('../src/composables/useSubjectContext.js', import.meta.url)
const apiUrl = new URL('../src/api.js', import.meta.url)
const appLayoutUrl = new URL('../src/layouts/AppLayout.vue', import.meta.url)
const homeUrl = new URL('../src/views/Home.vue', import.meta.url)
const knowledgeGraphUrl = new URL('../src/views/KnowledgeGraph.vue', import.meta.url)

async function importOptional(url) {
  try {
    return await import(url)
  } catch (error) {
    if (error?.code === 'ERR_MODULE_NOT_FOUND') return {}
    throw error
  }
}

async function importComposableForTest(url) {
  const source = await readFile(url, 'utf8')
  const vueUrl = import.meta.resolve('vue')
  const executableSource = source.replace("from 'vue'", `from '${vueUrl}'`)
  return import(`data:text/javascript;base64,${Buffer.from(executableSource).toString('base64')}`)
}

const {
  resolveActivePath,
  subjectNeedsSetup,
  buildSubjectQuery
} = await importOptional(subjectContextUrl)
const { useSubjectContext } = await importComposableForTest(composableUrl)

const paths = [
  { id: 7, subject: '数学', title: '高等数学', status: 'active' },
  { id: '8', subject: '英语', title: '大学英语', status: 'active' },
  { id: 9, subject: '', title: '未分类', status: 'active' },
  { id: 10, subject: '物理', title: '大学物理', status: 'archived' }
]

function assertPureFunctionsExist() {
  assert.equal(typeof resolveActivePath, 'function')
  assert.equal(typeof subjectNeedsSetup, 'function')
  assert.equal(typeof buildSubjectQuery, 'function')
}

function getSubjectContext() {
  assert.equal(typeof useSubjectContext, 'function')
  return useSubjectContext()
}

function deferred() {
  let resolve
  let reject
  const promise = new Promise((resolvePromise, rejectPromise) => {
    resolve = resolvePromise
    reject = rejectPromise
  })
  return { promise, resolve, reject }
}

test('route subject and path pair takes priority with string-safe ids', () => {
  assertPureFunctionsExist()

  const result = resolveActivePath(
    paths,
    { active_subject: '数学', active_path_id: 7 },
    { subject: '英语', path_id: 8 }
  )

  assert.equal(result, paths[1])
})

test('an invalid route pair falls back to the valid backend pair', () => {
  assertPureFunctionsExist()

  const result = resolveActivePath(
    paths,
    { active_subject: '数学', active_path_id: '7' },
    { subject: '数学', path_id: 8 }
  )

  assert.equal(result, paths[0])
})

test('invalid authoritative pairs fall back to the first active path with a subject', () => {
  assertPureFunctionsExist()

  const result = resolveActivePath(
    paths,
    { active_subject: '英语', active_path_id: 7 },
    { subject: '物理', path_id: 999 }
  )

  assert.equal(result, paths[0])
  assert.equal(resolveActivePath([{ id: 1, subject: '', status: 'active' }]), null)
})

test('subject setup is required when its option has no path id', () => {
  assertPureFunctionsExist()

  assert.equal(subjectNeedsSetup('数学', [{ subject: '数学', path_id: 7 }]), false)
  assert.equal(subjectNeedsSetup('英语', [{ subject: '英语', path_id: null }]), true)
  assert.equal(subjectNeedsSetup('物理', [{ subject: '数学', path_id: 7 }]), true)
  assert.equal(subjectNeedsSetup('计算机', [{ subject: '计算机', id: 0 }]), false)
})

test('subject query preserves extras and lets the active path override authority', () => {
  assertPureFunctionsExist()

  assert.deepEqual(
    buildSubjectQuery(paths[1], { tab: 'overview', subject: '旧学科', path_id: '2' }),
    { tab: 'overview', subject: '英语', path_id: '8' }
  )
  assert.deepEqual(
    buildSubjectQuery(null, { tab: 'overview', subject: '保留', path_id: '3' }),
    { tab: 'overview', subject: '保留', path_id: '3' }
  )
  assert.deepEqual(buildSubjectQuery(null, {}), {})
})

test('composable instances share the same module-level refs', () => {
  const first = getSubjectContext()
  const second = getSubjectContext()

  for (const key of ['context', 'loading', 'switching', 'error', 'loadedUserId']) {
    assert.equal(first[key], second[key])
  }
  first.resetContext()
})

test('load caches the same user and reloads when the user changes', async () => {
  const subjectContext = getSubjectContext()
  subjectContext.resetContext()
  const calls = []
  const api = {
    async getLearningContext(userId) {
      calls.push(userId)
      return { active_subject: `subject-${userId}`, active_path_id: userId }
    }
  }

  await subjectContext.loadContext(api, 1)
  await subjectContext.loadContext(api, 1)
  assert.deepEqual(calls, [1])

  await subjectContext.loadContext(api, 2)
  assert.deepEqual(calls, [1, 2])
  assert.equal(subjectContext.loadedUserId.value, 2)
  subjectContext.resetContext()
})

test('a rejected switch preserves context, records the error, and rethrows it', async () => {
  const subjectContext = getSubjectContext()
  subjectContext.resetContext()
  await subjectContext.loadContext({
    async getLearningContext() {
      return { active_subject: '数学', active_path_id: 7 }
    }
  }, 1)
  const previousContext = subjectContext.context.value
  const failure = new Error('PATCH failed')

  await assert.rejects(
    subjectContext.switchContext({
      async updateLearningContext() {
        throw failure
      }
    }, 1, { subject: '英语', path_id: 8 }),
    (error) => error === failure
  )

  assert.equal(subjectContext.context.value, previousContext)
  assert.equal(subjectContext.error.value, failure)
  subjectContext.resetContext()
})

test('reset clears all mutable module state', () => {
  const subjectContext = getSubjectContext()
  subjectContext.context.value = { active_subject: '数学' }
  subjectContext.loadedUserId.value = 1
  subjectContext.error.value = new Error('stale')
  subjectContext.loading.value = true
  subjectContext.switching.value = true

  subjectContext.resetContext()

  assert.equal(subjectContext.context.value, null)
  assert.equal(subjectContext.loadedUserId.value, null)
  assert.equal(subjectContext.error.value, null)
  assert.equal(subjectContext.loading.value, false)
  assert.equal(subjectContext.switching.value, false)
})

test('a fast switch invalidates a slow load and owns the visible state', async () => {
  const subjectContext = getSubjectContext()
  subjectContext.resetContext()
  const slowGet = deferred()
  const fastPatch = deferred()
  const loadPromise = subjectContext.loadContext({
    getLearningContext: () => slowGet.promise
  }, 1)

  const switchPromise = subjectContext.switchContext({
    updateLearningContext: () => fastPatch.promise
  }, 1, { subject: '英语', path_id: 8 })
  assert.equal(subjectContext.loading.value, false)
  assert.equal(subjectContext.switching.value, true)

  const switched = { active_subject: '英语', active_path_id: 8 }
  fastPatch.resolve(switched)
  await switchPromise
  slowGet.resolve({ active_subject: '数学', active_path_id: 7 })
  await loadPromise

  assert.deepEqual(subjectContext.context.value, switched)
  assert.equal(subjectContext.loadedUserId.value, 1)
  assert.equal(subjectContext.loading.value, false)
  assert.equal(subjectContext.switching.value, false)
  subjectContext.resetContext()
})

test('a newer load invalidates a slow switch and owns both status flags', async () => {
  const subjectContext = getSubjectContext()
  subjectContext.resetContext()
  await subjectContext.loadContext({
    async getLearningContext() {
      return { active_subject: '数学', active_path_id: 7 }
    }
  }, 1)

  const slowPatch = deferred()
  const fastGet = deferred()
  let getCalls = 0
  const switchPromise = subjectContext.switchContext({
    updateLearningContext: () => slowPatch.promise
  }, 1, { subject: '英语', path_id: 8 })
  const loadPromise = subjectContext.loadContext({
    getLearningContext() {
      getCalls += 1
      return fastGet.promise
    }
  }, 1)
  await Promise.resolve()
  const statusDuringLoad = {
    loading: subjectContext.loading.value,
    switching: subjectContext.switching.value,
    getCalls
  }

  const loaded = { active_subject: '数学', active_path_id: 7, marker: 'fresh-load' }
  fastGet.resolve(loaded)
  await loadPromise
  slowPatch.resolve({ active_subject: '英语', active_path_id: 8 })
  await switchPromise

  assert.deepEqual(statusDuringLoad, { loading: true, switching: false, getCalls: 1 })
  assert.deepEqual(subjectContext.context.value, loaded)
  subjectContext.resetContext()
})

test('out-of-order switches only let the latest intent commit', async () => {
  const subjectContext = getSubjectContext()
  subjectContext.resetContext()
  const firstPatch = deferred()
  const secondPatch = deferred()
  const api = {
    updateLearningContext(_userId, payload) {
      return payload.path_id === 7 ? firstPatch.promise : secondPatch.promise
    }
  }

  const firstPromise = subjectContext.switchContext(api, 1, { subject: '数学', path_id: 7 })
  const secondPromise = subjectContext.switchContext(api, 1, { subject: '英语', path_id: 8 })
  const latest = { active_subject: '英语', active_path_id: 8 }
  secondPatch.resolve(latest)
  await secondPromise
  firstPatch.resolve({ active_subject: '数学', active_path_id: 7 })
  await firstPromise

  assert.deepEqual(subjectContext.context.value, latest)
  assert.equal(subjectContext.switching.value, false)
  subjectContext.resetContext()
})

test('loading a new user clears the prior account before await and stays empty on failure', async () => {
  const subjectContext = getSubjectContext()
  subjectContext.resetContext()
  await subjectContext.loadContext({
    async getLearningContext() {
      return { active_subject: '数学', active_path_id: 7 }
    }
  }, 1)

  const nextUserGet = deferred()
  const failure = new Error('user 2 GET failed')
  const loadPromise = subjectContext.loadContext({
    getLearningContext: () => nextUserGet.promise
  }, 2)
  const stateBeforeAwait = {
    context: subjectContext.context.value,
    loadedUserId: subjectContext.loadedUserId.value
  }
  nextUserGet.reject(failure)
  await assert.rejects(loadPromise, (error) => error === failure)

  assert.deepEqual(stateBeforeAwait, { context: null, loadedUserId: null })
  assert.equal(subjectContext.context.value, null)
  assert.equal(subjectContext.loadedUserId.value, null)
  assert.equal(subjectContext.error.value, failure)
  subjectContext.resetContext()
})

test('reset invalidates an in-flight load so it cannot revive state', async () => {
  const subjectContext = getSubjectContext()
  subjectContext.resetContext()
  const slowGet = deferred()
  const loadPromise = subjectContext.loadContext({
    getLearningContext: () => slowGet.promise
  }, 1)

  subjectContext.resetContext()
  slowGet.resolve({ active_subject: '数学', active_path_id: 7 })
  await loadPromise

  assert.equal(subjectContext.context.value, null)
  assert.equal(subjectContext.loadedUserId.value, null)
  assert.equal(subjectContext.error.value, null)
  assert.equal(subjectContext.loading.value, false)
  assert.equal(subjectContext.switching.value, false)
})

test('concurrent loads for the same user reuse one in-flight GET promise', async () => {
  const subjectContext = getSubjectContext()
  subjectContext.resetContext()
  const getResult = deferred()
  let getCalls = 0
  const api = {
    getLearningContext() {
      getCalls += 1
      return getResult.promise
    }
  }

  const firstPromise = subjectContext.loadContext(api, 1)
  const secondPromise = subjectContext.loadContext(api, 1)
  assert.equal(firstPromise, secondPromise)
  assert.equal(getCalls, 1)

  getResult.resolve({ active_subject: '数学', active_path_id: 7 })
  await firstPromise
  assert.equal(getCalls, 1)
  subjectContext.resetContext()
})

test('api exposes GET and PATCH learning-context methods', async () => {
  const source = await readFile(apiUrl, 'utf8')

  assert.match(source, /getLearningContext:\s*getLearningContextRequest/)
  assert.match(source, /updateLearningContext:\s*updateLearningContextRequest/)
  assert.match(source, /api\.get\(`\/users\/\$\{userId\}\/learning-context`,\s*withSilentError\(\)\)/)
  assert.match(source, /api\.patch\(`\/users\/\$\{userId\}\/learning-context`,\s*payload,\s*withSilentError\(\)\)/)
})

test('AppLayout exposes guarded subject switching and subject-aware navigation', async () => {
  const source = await readFile(appLayoutUrl, 'utf8')

  assert.match(source, /class="[^"]*desktop-subject-switcher/)
  assert.match(source, /class="[^"]*mobile-subject-switcher/)
  assert.match(source, /<el-dialog[\s\S]*onboardingGoals/)
  assert.match(source, /:disabled="switching \|\| generating"/)
  assert.match(source, /await planLearningPathForUser[\s\S]*await switchContext/)
  assert.match(source, /function navigateMain\([\s\S]*buildSubjectQuery/)
  assert.doesNotMatch(source, /<el-menu[^>]*\srouter(?:\s|>)/)
  assert.doesNotMatch(source, /@click="router\.push\(item\.path\)"/)
})

test('Home resolves the active path from route and backend context and refreshes on query changes', async () => {
  const source = await readFile(homeUrl, 'utf8')

  assert.match(source, /useRoute\(\)/)
  assert.match(source, /resolveActivePath\(paths\.value,\s*context\.value \|\| \{\},\s*route\.query\)/)
  assert.match(source, /watch\([\s\S]*route\.query\.subject[\s\S]*route\.query\.path_id/)
  assert.match(source, /pathsRequestEpoch/)
  assert.match(source, /await switchContext\(api,\s*user\.value\.id/)
  assert.doesNotMatch(source, /currentPath\.value\s*=\s*paths\.value\[0\]/)
})

test('KnowledgeGraph prefers an explicit document then the routed subject', async () => {
  const source = await readFile(knowledgeGraphUrl, 'utf8')

  assert.match(source, /route\.query\.document_id/)
  assert.match(source, /route\.query\.subject/)
  assert.match(source, /courseCards\.value\.find\([^)]*item\.subject/)
})
