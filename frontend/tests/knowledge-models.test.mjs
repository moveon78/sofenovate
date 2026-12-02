import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

import {
  knowledgeModelLabel,
  knowledgeModelPreferenceKey,
  resolveKnowledgeModel
} from '../src/utils/knowledgeModels.mjs'

const status = {
  default_spark_model: 'lite',
  spark_models: [
    { id: 'hybrid', configured: true },
    { id: 'lite', configured: true },
    { id: 'spark-x-flash', configured: true },
    { id: 'spark-x', configured: true }
  ]
}

test('model choice defaults to hybrid and preserves a configured user choice', () => {
  assert.equal(resolveKnowledgeModel(status, ''), 'hybrid')
  assert.equal(resolveKnowledgeModel(status, 'spark-x'), 'spark-x')
})

test('DeepSeek becomes the default when the backend reports it as the selected provider', () => {
  assert.equal(resolveKnowledgeModel({
    default_spark_model: 'deepseek',
    default_ai_model: 'deepseek',
    spark_models: [
      { id: 'deepseek', configured: true },
      { id: 'hybrid', configured: true },
      { id: 'lite', configured: true },
      { id: 'spark-x', configured: true }
    ]
  }, ''), 'deepseek')
})

test('unconfigured saved model falls back without consuming an unavailable model', () => {
  assert.equal(
    resolveKnowledgeModel({
      default_spark_model: 'lite',
      spark_models: [
        { id: 'lite', configured: false },
        { id: 'spark-x', configured: true }
      ]
    }, 'lite'),
    'spark-x'
  )
})

test('model preference and labels are stable per user', () => {
  assert.equal(knowledgeModelPreferenceKey(3), 'knowledge-model-v3:3')
  assert.equal(knowledgeModelLabel('deepseek'), 'DeepSeek')
  assert.equal(knowledgeModelLabel('lite'), 'Lite')
  assert.equal(knowledgeModelLabel('spark-x'), 'X2')
  assert.equal(knowledgeModelLabel('spark-x-flash'), 'X2-Flash')
  assert.equal(knowledgeModelLabel('hybrid'), '智能混合')
})

test('knowledge workspace accepts DeepSeek as the model backend but still requires ChatDoc', async () => {
  const source = await readFile(
    new URL('../src/views/KnowledgeWorkspace.vue', import.meta.url),
    'utf8'
  )
  assert.match(source, /chatdoc_configured && \(status\.value\?\.deepseek_configured \|\| status\.value\?\.spark_configured\)/)
})

test('retry refreshes provider status before choosing a model', async () => {
  const source = await readFile(
    new URL('../src/views/KnowledgeWorkspace.vue', import.meta.url),
    'utf8'
  )
  const retryBody = source.match(/async function retrySelected\(\) \{([\s\S]*?)\n\}/)?.[1] || ''

  assert.match(retryBody, /await loadStatus\(\)/)
  assert.ok(
    retryBody.indexOf('await loadStatus()') < retryBody.indexOf('api.retryKnowledgeJob'),
    'status refresh must happen before the retry request'
  )
})
