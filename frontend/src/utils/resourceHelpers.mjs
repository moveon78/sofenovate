export const RESOURCE_TYPES = [
  { value: 'lecture_doc', label: '讲解文档', short: '文档', tag: 'primary' },
  { value: 'mind_map', label: '思维导图', short: '导图', tag: 'success' },
  { value: 'practice_questions', label: '练习题目', short: '题目', tag: 'warning' },
  { value: 'code_example', label: '代码案例', short: '代码', tag: 'danger' },
  { value: 'reading_material', label: '拓展阅读', short: '阅读', tag: 'info' },
  { value: 'animation_script', label: '动画分镜', short: '动画', tag: 'success' },
  { value: 'presentation_deck', label: 'PPT 学习课件', short: 'PPT', tag: 'primary' }
]

export const DIFF_MAP = { easy: 'success', medium: 'warning', hard: 'danger' }
export const DIFF_TEXT = { easy: '简单', medium: '中等', hard: '困难' }

export function typeMeta(type) {
  return RESOURCE_TYPES.find((item) => item.value === type) || { label: type, short: type, tag: 'info' }
}

export function statusMeta(status) {
  const map = {
    active: { label: '待学习', tag: 'info' },
    in_progress: { label: '学习中', tag: 'warning' },
    completed: { label: '已阅读', tag: 'success' }
  }
  return map[status] || map.active
}

export function formatTime(dateStr) {
  if (!dateStr) return ''
  return new Date(dateStr).toLocaleDateString('zh-CN')
}

export function formatDateTime(dateStr) {
  if (!dateStr) return ''
  const date = new Date(dateStr)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

export function citationCount(resource) {
  return Array.isArray(resource?.citations) ? resource.citations.length : 0
}

function stripOuterFence(value) {
  return String(value || '')
    .trim()
    .replace(/^```(?:json|markdown|md)?\s*/i, '')
    .replace(/\s*```$/, '')
    .trim()
}

function lectureItemsToMarkdown(items) {
  const clean = (items || []).map(item => String(item || '').trim()).filter(Boolean)
  return clean.length ? `## 核心内容\n\n${clean.map(item => `- ${item}`).join('\n')}` : ''
}

function parseJsonValue(value) {
  const text = stripOuterFence(value)
  try {
    return JSON.parse(text)
  } catch {
    return null
  }
}

function salvageTruncatedLectureItems(value) {
  const text = stripOuterFence(value)
  const contentIndex = text.search(/"content"\s*:\s*\[/)
  if (contentIndex < 0) return []
  const arrayStart = text.indexOf('[', contentIndex)
  if (arrayStart < 0) return []
  const items = []
  const stringPattern = /"((?:\\.|[^"\\])*)"/g
  stringPattern.lastIndex = arrayStart + 1
  let match
  while ((match = stringPattern.exec(text))) {
    try {
      items.push(JSON.parse(`"${match[1]}"`))
    } catch {
      // Ignore only the incomplete trailing item.
    }
  }
  return items
}

export function normalizeContentValue(value, resourceType = '') {
  if (resourceType === 'lecture_doc' && Array.isArray(value)) {
    return lectureItemsToMarkdown(value)
  }
  if (Array.isArray(value) || (value && typeof value === 'object')) {
    return JSON.stringify(value, null, 2)
  }
  return String(value || '').trim()
}

export function parseStructuredResource(value) {
  if (typeof value !== 'string') return null
  const text = stripOuterFence(value)
  if (!text.startsWith('{')) return null
  try {
    const parsed = JSON.parse(text)
    return typeof parsed === 'object' && parsed ? parsed : null
  } catch {
    return null
  }
}

export function parsePracticeQuestions(value) {
  if (typeof value !== 'string') return []
  const text = value.trim()
  if (!text.startsWith('[')) return []
  try {
    const parsed = JSON.parse(text)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function isPresentationPayload(value, resourceType = '') {
  return resourceType === 'presentation_deck' && Array.isArray(value?.slides)
}

function presentationPreviewText(value) {
  return (value?.slides || [])
    .flatMap((slide) => [slide?.title, slide?.subtitle, ...(Array.isArray(slide?.bullets) ? slide.bullets : [])])
    .map((item) => String(item || '').trim())
    .filter(Boolean)
    .join(' · ')
}

export function normalizeResourcePayload(resource = {}) {
  const normalized = { ...resource }
  const parsed = parseStructuredResource(resource.content)
  const hasPresentationSlides = isPresentationPayload(parsed, normalized.resource_type)

  if (parsed) {
    normalized.resource_type = parsed.type || normalized.resource_type
    normalized.title = parsed.title || normalized.title
    normalized.content = hasPresentationSlides
      ? JSON.stringify(parsed)
      : normalizeContentValue(parsed.content, normalized.resource_type)
    normalized.tags = Array.isArray(parsed.tags) && parsed.tags.length ? parsed.tags : normalized.tags
    normalized.difficulty = parsed.difficulty || normalized.difficulty
    normalized.estimated_minutes = parsed.estimated_minutes || normalized.estimated_minutes
  } else if (normalized.content) {
    const bareValue = parseJsonValue(normalized.content)
    if (normalized.resource_type === 'lecture_doc' && Array.isArray(bareValue)) {
      normalized.content = lectureItemsToMarkdown(bareValue)
    } else if (normalized.resource_type === 'lecture_doc') {
      const salvaged = salvageTruncatedLectureItems(normalized.content)
      normalized.content = salvaged.length
        ? lectureItemsToMarkdown(salvaged)
        : stripOuterFence(normalized.content)
    } else {
      normalized.content = normalizeContentValue(normalized.content, normalized.resource_type)
    }
  }

  if (hasPresentationSlides) {
    normalized.content_preview = presentationPreviewText(parsed)
  } else if (!normalized.content_preview) {
    normalized.content_preview = (normalized.content || '').slice(0, 200)
  } else {
    const parsedPreview = parseStructuredResource(normalized.content_preview)
    if (parsedPreview) {
      normalized.content_preview = normalizeContentValue(parsedPreview.content, normalized.resource_type).slice(0, 200)
    } else {
      normalized.content_preview = normalizeContentValue(normalized.content_preview).slice(0, 200)
    }
  }

  return normalized
}

function unwrapMarkdownLinks(value) {
  const source = String(value || '')
  let text = ''
  let cursor = 0

  while (cursor < source.length) {
    const labelStart = source.indexOf('[', cursor)
    const labelEnd = labelStart < 0 ? -1 : source.indexOf('](', labelStart + 1)
    if (labelEnd < 0) return text + source.slice(cursor)

    const markerStart = labelStart > cursor && source[labelStart - 1] === '!' ? labelStart - 1 : labelStart
    let depth = 1
    let urlEnd = labelEnd + 2
    while (urlEnd < source.length && depth > 0) {
      if (source[urlEnd] === '(') depth += 1
      if (source[urlEnd] === ')') depth -= 1
      urlEnd += 1
    }

    if (depth > 0) {
      text += source.slice(cursor, labelStart + 1)
      cursor = labelStart + 1
      continue
    }

    text += source.slice(cursor, markerStart) + source.slice(labelStart + 1, labelEnd)
    cursor = urlEnd
  }

  return text
}

function plainTextPreview(value) {
  return unwrapMarkdownLinks(value)
    .replace(/^\s{0,3}(?:#{1,6}\s+|>\s?|[-*+]\s+|\d+[.)]\s+)/gm, '')
    .replace(/\s+#+(?=\s|$)/g, ' ')
    .replace(/(\*\*|__|~~|`|\*)/g, '')
    .replace(/(^|[^\p{L}\p{N}])_([^_\n]+?)_(?=[^\p{L}\p{N}]|$)/gu, '$1$2')
    .replace(/\s+/g, ' ')
    .trim()
}

function decodeStructuredString(value) {
  try {
    return JSON.parse(`"${value}"`)
  } catch {
    return String(value || '')
      .replace(/\\n/g, '\n')
      .replace(/\\"/g, '"')
      .replace(/\\\\/g, '\\')
  }
}

function extractStructuredPreview(value) {
  const source = stripOuterFence(value)
  const stringField = source.match(/"(?:content|summary|description)"\s*:\s*"((?:\\.|[^"\\])*)/)
  if (stringField) return decodeStructuredString(stringField[1])
  const firstListItem = source.match(/"(?:content|items|bullets)"\s*:\s*\[\s*"((?:\\.|[^"\\])*)/)
  if (firstListItem) return decodeStructuredString(firstListItem[1])
  return source
}

export function resourcePreviewText(resource) {
  const normalized = normalizeResourcePayload(resource)
  return plainTextPreview(extractStructuredPreview(
    normalized.content_preview || normalized.content || resource?.content_preview || ''
  ))
}

/**
 * Score how well a resource matches stage/topic focus. Higher = more relevant.
 */
export function scoreResourcePriority(resource, {
  focusTopic = '',
  focusStage = '',
  focusSubject = '',
  stageResourceHints = [],
  stageTopics = []
} = {}) {
  let score = 0
  const topicKey = String(focusTopic || '').toLowerCase()
  const stageKey = String(focusStage || '').toLowerCase()
  const hay = `${resource.title || ''} ${resource.topic || ''} ${resource.subject || ''} ${JSON.stringify(resource.tags || [])}`.toLowerCase()

  if (topicKey && hay.includes(topicKey)) score += 100
  if (stageKey && hay.includes(stageKey)) score += 60

  for (const hint of stageResourceHints) {
    const h = String(hint || '').toLowerCase()
    if (h && hay.includes(h)) score += 80
  }
  for (const topic of stageTopics) {
    const t = String(topic || '').toLowerCase()
    if (t && hay.includes(t)) score += 50
  }

  if (focusSubject && resource.subject === focusSubject) score += 15
  if (resource.learning_status === 'in_progress') score += 20
  if (resource.learning_status === 'active') score += 8
  if (resource.learning_status === 'completed') score -= 10
  if (resource.resource_type === 'lecture_doc') score += 5
  return score
}

/** Within a stage-required list: incomplete first, then completed. */
function lecturePriorityRank(resource = {}) {
  const understood = ['understood', 'skipped_by_diagnostic'].includes(resource.understanding_status)
  if (understood) return 2
  const read =
    resource.learning_status === 'completed' ||
    resource.reading_status === 'read' ||
    Number(resource.progress_percent || 0) >= 100
  if (read) return 1
  return 0
}

/** Unfinished lectures first, then finished-but-unverified, then understood. */
export function sortStageRequired(items = []) {
  return [...items].sort((a, b) => {
    const rankDiff = lecturePriorityRank(a) - lecturePriorityRank(b)
    if (rankDiff !== 0) return rankDiff
    return 0
  })
}

export function simplifyAgentName(name = '') {
  return String(name).replace(/^ResourceAgent-/, 'ResourceAgent / ')
}

export function workflowStatusType(status = '') {
  if (status === 'failed') return 'danger'
  if (status === 'running') return 'warning'
  return 'success'
}

export function workflowStatusText(status = '') {
  if (status === 'failed') return '失败'
  if (status === 'running') return '进行中'
  return '已完成'
}

export function workflowStageHint(stepName = '') {
  const hints = {
    '画像分析': '读取学生画像、练习表现和主题诉求，确定资源粒度。',
    '资料检索': '从课程知识库中命中相关片段，为生成内容提供依据。',
    '路径规划': '结合阶段目标与薄弱点规划当前资源在学习路径中的位置。',
    '资源生成': '由专业资源 Agent 生成文档、导图、习题、代码或动画分镜。',
    '安全校验': '对输出内容的规范性、可读性和安全性做最终检查。'
  }
  return hints[stepName] || '该步骤已完成对应的智能体任务。'
}

export function workflowTone(stepName = '') {
  const tones = {
    '画像分析': 'tone-blue',
    '资料检索': 'tone-violet',
    '路径规划': 'tone-amber',
    '资源生成': 'tone-green',
    '安全校验': 'tone-slate'
  }
  return tones[stepName] || 'tone-blue'
}
