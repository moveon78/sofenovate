import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const source = readFileSync(
  new URL('../src/components/resources/ResourceDetailDialog.vue', import.meta.url),
  'utf8'
)

test('lecture completion CTA is below the content tabs and old top completion action is gone', () => {
  const tabsEnd = source.indexOf('</el-tabs>')
  const completion = source.indexOf('class="lecture-completion"')

  assert.ok(tabsEnd >= 0)
  assert.ok(completion > tabsEnd)
  assert.ok(source.includes('已学完，开始测试'))
  assert.equal(source.includes('@click="onPrimaryAction"'), false)
})

test('bound lecture opening prepares the exit ticket before navigation', () => {
  assert.ok(source.includes('async function prepareExitTicket'))
  assert.ok(source.includes('api.startStageAssessment'))
  assert.ok(source.includes('getOrCreateMasteryAttemptKey'))
})
