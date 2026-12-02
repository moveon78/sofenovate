import assert from 'node:assert/strict'
import test from 'node:test'

import { resourcePreviewText } from '../frontend/src/utils/resourceHelpers.mjs'

test('resource-card preview removes Markdown markers while retaining readable text', () => {
  const preview = resourcePreviewText({
    content_preview: '# Python 基础认知\n\n**导学问题**：如果只记住结论，却说不清为什么成立。'
  })

  assert.equal(preview, 'Python 基础认知 导学问题：如果只记住结论，却说不清为什么成立。')
})

test('resource-card preview preserves labels from nested Markdown links and images', () => {
  const preview = resourcePreviewText({
    content_preview: '## _强调_ __重点__ ## [资料](https://example.com/a_(b)) ![图](https://x/img_(2).png)'
  })

  assert.equal(preview, '强调 重点 资料 图')
})

test('resource-card preview extracts readable text from a truncated structured resource payload', () => {
  const preview = resourcePreviewText({
    resource_type: 'reading_material',
    content_preview: '{"type":"reading_material","content":"## 递归 **重点**：先识别终止条件，再处理递归调用。后续补充示例和练习'
  })

  assert.equal(preview, '递归 重点：先识别终止条件，再处理递归调用。后续补充示例和练习')
})
