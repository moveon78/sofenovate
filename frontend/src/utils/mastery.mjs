const STATE_META = {
  not_started: { label: '未开始', tone: 'muted', description: '尚无测验证据' },
  learning: { label: '学习中', tone: 'info', description: '正在通过讲义建立理解' },
  understood: { label: '已理解', tone: 'warning', description: '已通过讲义出门题' },
  provisional: { label: '初步掌握', tone: 'success', description: '已通过诊断或阶段测验' },
  stable: { label: '稳定掌握', tone: 'success', description: '已通过延迟复测' },
  needs_review: { label: '需复习', tone: 'danger', description: '需要针对性回补后复测' }
}

export function masteryAttemptStorageKey({
  userId,
  pathId,
  stageIndex,
  assessmentType,
  resourceId = ''
}) {
  return `mastery-attempt:${userId}:${pathId}:${stageIndex}:${assessmentType}:${resourceId || ''}`
}

export function createMasteryIdempotencyKey() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID()
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

export function getOrCreateMasteryAttemptKey(
  context,
  {
    storage = globalThis.sessionStorage,
    fresh = false,
    keyFactory = createMasteryIdempotencyKey
  } = {}
) {
  const key = masteryAttemptStorageKey(context)
  let value = fresh ? '' : storage?.getItem?.(key)
  if (!value) {
    value = keyFactory()
    storage?.setItem?.(key, value)
  }
  return value
}

export function masteryStateMeta(state) {
  return STATE_META[state] || STATE_META.not_started
}

export function formatAssessmentErrorDetail(detail) {
  if (detail?.request && !detail.response) {
    return '题目服务暂时不可用，请检查后端连接和 API 配置后重试。'
  }
  if (detail?.response?.data?.detail) {
    return formatAssessmentErrorDetail(detail.response.data.detail)
  }
  if (typeof detail === 'string' && detail.trim()) return detail.trim()
  if (detail && typeof detail === 'object') {
    return String(detail.message || detail.reason || '').trim() || '题目准备失败，请稍后重试'
  }
  return '题目准备失败，请稍后重试'
}

export function deriveMasteryPrimaryAction(progress) {
  if (progress?.can_complete) return { type: 'complete', label: '完成本阶段' }
  const next = progress?.next_action || {}
  const labels = {
    diagnostic: '开始阶段诊断',
    learn: '学习并完成讲义小测',
    stage_gate: '参加阶段测验',
    review: '开始延迟复测'
  }
  return {
    type: next.type || 'diagnostic',
    label: next.label || labels[next.type] || '开始阶段诊断',
    topic: next.topic || ''
  }
}

export function buildMasteryAssessmentRoute({
  pathId,
  stageIndex,
  assessmentType,
  resourceId,
  subject = '',
  stageName = ''
}) {
  const query = {
    mode: 'mastery',
    assessment_type: assessmentType,
    path_id: String(pathId || ''),
    stage_index: String(stageIndex || ''),
    subject,
    stage_name: stageName
  }
  if (resourceId) query.resource_id = String(resourceId)
  return { path: '/practice-center', query }
}

export function isLectureUnderstood(resource) {
  return ['understood', 'skipped_by_diagnostic'].includes(resource?.understanding_status)
}

export function isLectureRead(resource) {
  return (
    resource?.learning_status === 'completed' ||
    resource?.reading_status === 'read' ||
    Number(resource?.progress_percent || 0) >= 100
  )
}

function lectureQueueRank(resource = {}) {
  if (isLectureUnderstood(resource)) return 2
  if (isLectureRead(resource)) return 1
  return 0
}

/** Unfinished first, then read-but-unverified, then understood. */
export function sortLecturesForStage(resources = []) {
  return [...(resources || [])].sort((a, b) => lectureQueueRank(a) - lectureQueueRank(b))
}

/** First unfinished lecture in stage order (not yet understood / not diagnostically skipped). */
export function pickNextLecture(resources = []) {
  return sortLecturesForStage(resources).find((item) => !isLectureUnderstood(item)) || null
}

export function resourceEvidenceLabel(resource) {
  if (resource?.understanding_status === 'understood') return '已理解'
  if (resource?.understanding_status === 'skipped_by_diagnostic') return '诊断已掌握'
  if (isLectureRead(resource)) return '已学完 · 待小测'
  return '待学习'
}

/**
 * Map stage progress next_action / submit next_step into a single CTA descriptor.
 */
export function resolveLearningNextStep(progressOrStep = {}, { pathId, stageIndex, subject = '' } = {}) {
  if (progressOrStep?.type && progressOrStep?.label) {
    return {
      type: progressOrStep.type,
      label: progressOrStep.label,
      resource_id: progressOrStep.resource_id ?? null,
      path_id: progressOrStep.path_id ?? pathId,
      stage_index: progressOrStep.stage_index ?? stageIndex,
      subject: progressOrStep.subject || subject,
      topic: progressOrStep.topic || ''
    }
  }

  const progress = progressOrStep
  const next = progress?.next_action || {}
  const unfinished = pickNextLecture(progress?.resources || [])
  if (next.type === 'learn') {
    return {
      type: 'next_lecture',
      label: '学习下一份讲义',
      resource_id: unfinished?.id || null,
      path_id: pathId,
      stage_index: stageIndex,
      subject,
      topic: next.topic || unfinished?.topic || ''
    }
  }
  if (next.type === 'stage_gate') {
    return {
      type: 'stage_gate',
      label: '参加阶段测验',
      path_id: pathId,
      stage_index: stageIndex,
      subject,
      topic: next.topic || ''
    }
  }
  if (next.type === 'complete' || progress?.can_complete) {
    return {
      type: 'complete',
      label: '完成本阶段',
      path_id: pathId,
      stage_index: stageIndex,
      subject
    }
  }
  if (next.type === 'diagnostic') {
    return {
      type: 'diagnostic',
      label: '先做阶段诊断',
      path_id: pathId,
      stage_index: stageIndex,
      subject
    }
  }
  return {
    type: 'back_to_stage',
    label: '返回阶段页',
    path_id: pathId,
    stage_index: stageIndex,
    subject
  }
}

export const assessmentTypeMeta = {
  diagnostic: { title: '阶段诊断', description: '识别已经掌握、可以跳过的知识点' },
  exit_ticket: { title: '讲义出门题', description: '3 道小题验证是否真正理解本讲义' },
  stage_gate: { title: '阶段测验', description: '8–12 道题验证理解、应用与迁移能力' },
  delayed_review: { title: '延迟复测', description: '确认知识是否已经形成稳定掌握' }
}
