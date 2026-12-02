import katex from 'katex'

const EXPLICIT_MATH_PATTERN = /(\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|\$[^$\n]+?\$)/g
const IMPLICIT_SCRIPT_PATTERN = /(?<![A-Za-z0-9_])([A-Za-z])(?:_\{?([+-]?\d+)\}?|(\d+)|\^(?:\{([+-]?\d+)\}|([+-]?\d+)))(?![A-Za-z0-9])/g

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;')
}

function renderKatex(expression, displayMode = false) {
  try {
    return katex.renderToString(expression, {
      displayMode,
      throwOnError: false,
      strict: false,
      output: 'htmlAndMathml'
    })
  } catch {
    return escapeHtml(expression)
  }
}

function renderPlainText(text) {
  const value = String(text ?? '')
  let html = ''
  let cursor = 0

  for (const match of value.matchAll(IMPLICIT_SCRIPT_PATTERN)) {
    html += escapeHtml(value.slice(cursor, match.index))
    const variable = match[1]
    const subscript = match[2] ?? match[3]
    const superscript = match[4] ?? match[5]
    const expression = subscript != null
      ? `${variable}_{${subscript}}`
      : `${variable}^{${superscript}}`
    html += renderKatex(expression)
    cursor = match.index + match[0].length
  }

  html += escapeHtml(value.slice(cursor))
  return html.replace(/\r?\n/g, '<br>')
}

function unwrapMathToken(token) {
  if (token.startsWith('$$')) {
    return { expression: token.slice(2, -2), displayMode: true }
  }
  if (token.startsWith('\\[')) {
    return { expression: token.slice(2, -2), displayMode: true }
  }
  if (token.startsWith('\\(')) {
    return { expression: token.slice(2, -2), displayMode: false }
  }
  return { expression: token.slice(1, -1), displayMode: false }
}

export function renderMathText(text) {
  const value = String(text ?? '')
  let html = ''
  let cursor = 0

  for (const match of value.matchAll(EXPLICIT_MATH_PATTERN)) {
    html += renderPlainText(value.slice(cursor, match.index))
    const { expression, displayMode } = unwrapMathToken(match[0])
    html += renderKatex(expression.trim(), displayMode)
    cursor = match.index + match[0].length
  }

  html += renderPlainText(value.slice(cursor))
  return html
}

