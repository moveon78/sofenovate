import test from 'node:test'
import assert from 'node:assert/strict'

import { renderMathText } from '../src/utils/mathText.mjs'

test('renders bare variable indices such as x0 as mathematical subscripts', () => {
  const html = renderMathText('函数在x0处有定义')

  assert.match(html, /函数在/)
  assert.match(html, /class="katex"/)
  assert.match(html, /msupsub/)
  assert.doesNotMatch(html, />x0</)
})

test('renders explicit inline and display LaTeX delimiters', () => {
  const inline = renderMathText('当 $x_0 = 1$ 时')
  const display = renderMathText('\\[f(x)=x^2\\]')

  assert.match(inline, /class="katex"/)
  assert.match(display, /class="katex-display"/)
})

test('escapes question text instead of injecting raw html', () => {
  const html = renderMathText('<img src=x onerror=alert(1)> x_0')

  assert.doesNotMatch(html, /<img/)
  assert.match(html, /&lt;img/)
  assert.match(html, /class="katex"/)
})

test('does not rewrite alphanumeric words', () => {
  const html = renderMathText('H2O 与 ES2024')

  assert.match(html, /H2O/)
  assert.match(html, /ES2024/)
  assert.doesNotMatch(html, /class="katex"/)
})
