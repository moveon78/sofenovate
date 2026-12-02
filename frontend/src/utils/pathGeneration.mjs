export const PATH_GENERATION_PHASES = Object.freeze([
  { key: 'profile', label: '读取学习画像', progress: 15 },
  { key: 'stats', label: '分析练习数据', progress: 30 },
  { key: 'planning', label: 'AI 规划路径', progress: 60 },
  { key: 'switching', label: '保存并切换', progress: 90 },
  { key: 'complete', label: '完成', progress: 100 }
])

function phaseIndex(phase) {
  return PATH_GENERATION_PHASES.findIndex(item => item.key === phase)
}

export function createPathGenerationState() {
  return {
    status: 'idle',
    phase: '',
    phaseLabel: '准备生成',
    progress: 0,
    error: null,
    steps: PATH_GENERATION_PHASES.map(item => ({ ...item, status: 'pending' }))
  }
}

export function advancePathGeneration(state, phase, { progress } = {}) {
  const index = phaseIndex(phase)
  if (index < 0) return state
  const definition = PATH_GENERATION_PHASES[index]
  const completed = phase === 'complete'
  return {
    ...state,
    status: completed ? 'completed' : 'running',
    phase,
    phaseLabel: definition.label,
    progress: Math.max(state?.progress || 0, Number(progress ?? definition.progress)),
    error: null,
    steps: PATH_GENERATION_PHASES.map((item, itemIndex) => ({
      ...item,
      status: completed || itemIndex < index
        ? 'completed'
        : itemIndex === index ? 'running' : 'pending'
    }))
  }
}

export function formatPathGenerationError(error) {
  const status = error?.response?.status
  const detail = error?.response?.data?.detail
  const detailText = typeof detail === 'string' ? detail.trim() : ''
  if (status === 429) return 'AI 服务暂时繁忙或额度受限，请稍后重新生成。'
  if (error?.code === 'ECONNABORTED' || /timeout/i.test(error?.message || '')) {
    return '生成等待时间过长，请检查后端服务后重新生成。'
  }
  if (!error?.response && error?.request) return '无法连接后端服务，请确认后端正在运行后重试。'
  if (detailText && detailText !== 'Not Found') return detailText
  if (error?.message && error.message !== 'Not Found') return String(error.message)
  return '学习路径生成未完成，请重新生成。'
}

export function failPathGeneration(state, error) {
  const index = phaseIndex(state?.phase)
  const phaseLabel = index >= 0 ? PATH_GENERATION_PHASES[index].label : '生成路径'
  return {
    ...state,
    status: 'failed',
    error: {
      message: formatPathGenerationError(error),
      phaseLabel
    },
    steps: (state?.steps || []).map((step, itemIndex) => ({
      ...step,
      status: itemIndex === index ? 'failed' : step.status
    }))
  }
}

export function shouldUseLegacyLearningContext(error) {
  return error?.response?.status === 404 && error?.response?.data?.detail === 'Not Found'
}

function hasValue(value) {
  return value !== undefined && value !== null && String(value).trim() !== ''
}

export function buildLegacyLearningContext(pathsResponse = {}, subjectsResponse = {}, selection = {}) {
  const paths = Array.isArray(pathsResponse?.paths)
    ? pathsResponse.paths.filter(path => path?.status === 'active' && hasValue(path?.subject))
    : []
  const selectedPath = hasValue(selection?.path_id) && hasValue(selection?.subject)
    ? paths.find(path => String(path.id) === String(selection.path_id) && path.subject === selection.subject)
    : null
  const currentPath = selectedPath || paths[0] || null
  const availableBySubject = new Map()

  for (const path of paths) {
    if (!availableBySubject.has(path.subject)) {
      availableBySubject.set(path.subject, {
        subject: path.subject,
        path_id: path.id,
        title: path.title || null,
        status: path.status || null
      })
    }
  }
  for (const subject of subjectsResponse?.subjects || []) {
    if (!hasValue(subject) || availableBySubject.has(subject)) continue
    availableBySubject.set(subject, { subject, path_id: null, title: null, status: null })
  }

  return {
    active_subject: currentPath?.subject || null,
    active_path_id: currentPath?.id || null,
    current_path: currentPath,
    paths,
    available_subjects: [...availableBySubject.values()]
  }
}
