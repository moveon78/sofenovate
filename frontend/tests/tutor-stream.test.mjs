import test from 'node:test'
import assert from 'node:assert/strict'

import {
  TUTOR_IDLE_TIMEOUT_MS,
  parseTutorSseData,
  readWithIdleTimeout
} from '../src/utils/tutorStream.mjs'

test('tutor SSE parser recognizes completion and provider errors', () => {
  assert.deepEqual(parseTutorSseData('[DONE]'), { done: true, payload: null })
  assert.deepEqual(parseTutorSseData('{"content":"你好"}'), {
    done: false,
    payload: { content: '你好' }
  })

  assert.throws(
    () => parseTutorSseData('{"error":"讯飞繁忙","retryable":true,"code":10007}'),
    (error) => error.message === '讯飞繁忙' && error.retryable === true && error.code === 10007
  )
})

test('tutor stream reader has a bounded idle wait', async () => {
  assert.ok(TUTOR_IDLE_TIMEOUT_MS >= 10_000)
  const reader = { read: () => new Promise(() => {}) }
  await assert.rejects(readWithIdleTimeout(reader, 5), /响应等待超时/)
})
