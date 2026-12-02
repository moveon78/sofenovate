import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

import { resolveTutorModel, withTutorModel } from '../src/utils/tutorModels.mjs'

const status = {
  default_spark_model: 'lite',
  spark_models: [
    { id: 'lite', configured: true },
    { id: 'spark-x-flash', configured: true },
    { id: 'spark-x', configured: true }
  ]
}

test('tutor defaults to hybrid while preserving explicit model choices', () => {
  assert.equal(resolveTutorModel(status, ''), 'hybrid')
  assert.equal(resolveTutorModel(status, 'hybrid'), 'hybrid')
  assert.equal(resolveTutorModel(status, 'lite'), 'lite')
  assert.equal(resolveTutorModel(status, 'spark-x'), 'spark-x')
})

test('tutor defaults to DeepSeek when it is the configured backend default', () => {
  assert.equal(resolveTutorModel({
    default_spark_model: 'deepseek',
    default_ai_model: 'deepseek',
    spark_models: [
      { id: 'deepseek', configured: true },
      { id: 'lite', configured: true },
      { id: 'spark-x-flash', configured: true }
    ]
  }, ''), 'deepseek')
})

test('tutor stream payload always carries the selected model', () => {
  assert.deepEqual(withTutorModel({ question: '什么是子网掩码？' }, 'lite'), {
    question: '什么是子网掩码？',
    processing_model: 'lite'
  })
})

test('tutor page binds the shared preference and locks model switching while streaming', () => {
  const source = readFileSync(new URL('../src/views/AITutor.vue', import.meta.url), 'utf8')

  assert.match(source, /v-model="selectedSparkModel"/)
  assert.match(source, /:disabled="streaming \|\| modelStatusLoading"/)
  assert.match(source, /withTutorModel\(\{/)
  assert.match(source, /knowledgeModelPreferenceKey\(user\.value\.id\)/)
  assert.match(source, /e\?\.retryable/)
  assert.match(source, /已有回答因连接中断未能完整生成/)
})
