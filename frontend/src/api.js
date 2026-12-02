import axios from 'axios'
import { ElMessage } from 'element-plus'
import {
  buildLegacyLearningContext,
  shouldUseLegacyLearningContext
} from './utils/pathGeneration.mjs'
import {
  parseTutorSseData,
  readWithIdleTimeout
} from './utils/tutorStream.mjs'

const api = axios.create({
  baseURL: '/api',
  timeout: 60000
})

function cleanJsonLikeText(text = '') {
  return String(text || '')
    .replace(/```json/gi, '')
    .replace(/```/g, '')
    .replace(/[“”]/g, '"')
    .replace(/[‘’]/g, '"')
    .replace(/：/g, ':')
    .trim()
}

function parseJsonLikeText(text) {
  const cleaned = cleanJsonLikeText(text)
  if (!cleaned) return null
  const candidates = [cleaned]
  for (const pattern of [/\[[\s\S]*\]/, /\{[\s\S]*\}/]) {
    const match = cleaned.match(pattern)
    if (match) candidates.unshift(match[0])
  }
  const expandedCandidates = []
  for (const candidate of candidates) {
    expandedCandidates.push(candidate)
    const repaired = candidate
      .replace(/""([A-Za-z0-9_\u4e00-\u9fff]+)"\s*:/g, '"$1":')
      .replace(/,(\s*[}\]])/g, '$1')
    if (repaired !== candidate) expandedCandidates.push(repaired)
  }
  for (const candidate of expandedCandidates) {
    try {
      return JSON.parse(candidate)
    } catch {}
  }
  return null
}

function normalizeStringList(value) {
  if (Array.isArray(value)) return value.map(item => String(item).trim()).filter(Boolean)
  if (typeof value === 'string' && value.trim()) {
    return value
      .split(/[\n,;；]/)
      .map(item => item.replace(/^[-*]\s*/, '').trim())
      .filter(Boolean)
  }
  return []
}

function normalizeStageCompletion(raw, topics = [], stageName = '') {
  const data = raw && typeof raw === 'object' && !Array.isArray(raw) ? raw : {}
  const topicList = normalizeStringList(topics)
  let lectureTopics = normalizeStringList(data.lecture_topics)
  if (!lectureTopics.length) lectureTopics = topicList.slice()
  if (!lectureTopics.length && stageName) lectureTopics = [stageName]

  let requiredLectures = Number(data.required_lectures)
  if (!Number.isFinite(requiredLectures) || requiredLectures <= 0) {
    requiredLectures = Math.min(Math.max(lectureTopics.length || topicList.length || 3, 3), 6)
  }
  requiredLectures = Math.max(3, Math.min(requiredLectures, 6))
  const expansionTopics = [
    `${stageName || '本阶段'}综合应用`,
    `${stageName || '本阶段'}典型案例`,
    `${stageName || '本阶段'}常见误区与迁移`
  ]
  while (lectureTopics.length < requiredLectures) {
    const pool = [...expansionTopics, ...(topicList.length ? topicList : [stageName || '核心概念'])]
    const candidate = pool.find(item => !lectureTopics.includes(item))
    lectureTopics.push(candidate || `${stageName || '本阶段'}讲义${lectureTopics.length + 1}`)
  }
  lectureTopics = lectureTopics.slice(0, requiredLectures)

  let requiredPractice = Number(data.required_practice)
  if (!Number.isFinite(requiredPractice) || requiredPractice <= 0) {
    requiredPractice = Math.max((topicList.length || 2) * 3, 8)
  }
  requiredPractice = Math.max(8, Math.min(requiredPractice, 12))

  let minAccuracy = Number(data.min_accuracy)
  if (!Number.isFinite(minAccuracy) || minAccuracy <= 0) minAccuracy = 0.8
  minAccuracy = Math.max(0.8, Math.min(minAccuracy, 0.95))

  let passScore = Number(data.pass_score)
  if (!Number.isFinite(passScore) || passScore <= 0) passScore = Math.round(minAccuracy * 100)

  let summary = typeof data.summary === 'string' ? data.summary.trim() : ''
  if (!summary) {
    summary = `完成阶段诊断，理解 ${requiredLectures} 个知识目标，并通过 ${requiredPractice} 题阶段测验（正确率 ≥ ${Math.round(minAccuracy * 100)}%）`
  }

  return {
    required_lectures: requiredLectures,
    required_practice: requiredPractice,
    min_accuracy: minAccuracy,
    lecture_topics: lectureTopics,
    pass_score: passScore,
    summary
  }
}

function normalizeLearningStage(stage, index) {
  let payload = stage
  if (typeof payload === 'string') {
    const parsed = parseJsonLikeText(payload)
    payload = parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : { name: payload }
  }
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) return null
  const topics = normalizeStringList(payload.topics)
  const name = String(payload.name || `阶段 ${index + 1}`).trim()
  return {
    stage: Number(payload.stage || index + 1),
    name,
    goals: normalizeStringList(payload.goals),
    topics,
    resources: normalizeStringList(payload.resources),
    estimated_hours: Number(payload.estimated_hours || 0),
    prerequisites: normalizeStringList(payload.prerequisites),
    completion: normalizeStageCompletion(payload.completion || payload.requirements, topics, name),
    knowledge_objectives: Array.isArray(payload.knowledge_objectives) ? payload.knowledge_objectives : [],
    assessment_blueprint: payload.assessment_blueprint || null
  }
}

function normalizeLearningPath(path) {
  if (!path || typeof path !== 'object') return path

  let payload = { ...path }
  for (const field of ['description', 'title']) {
    const value = payload[field]
    if (typeof value !== 'string') continue
    const embedded = parseJsonLikeText(value)
    if (embedded && typeof embedded === 'object' && !Array.isArray(embedded) && (
      embedded.stages || embedded.title || embedded.description || embedded.total_estimated_hours
    )) {
      payload = {
        ...payload,
        title: embedded.title || payload.title,
        description: embedded.description || payload.description,
        stages: embedded.stages ?? payload.stages,
        total_estimated_hours: embedded.total_estimated_hours ?? payload.total_estimated_hours
      }
      break
    }
  }

  let stages = payload.stages
  if (typeof stages === 'string') {
    const parsed = parseJsonLikeText(stages)
    stages = Array.isArray(parsed) ? parsed : []
  }
  const normalizedStages = Array.isArray(stages)
    ? stages.map((stage, index) => normalizeLearningStage(stage, index)).filter(Boolean)
    : []

  const totalEstimatedHours = Number(payload.total_estimated_hours || 0) > 0
    ? Number(payload.total_estimated_hours || 0)
    : normalizedStages.reduce((sum, stage) => sum + Number(stage.estimated_hours || 0), 0)

  return {
    ...payload,
    title: String(payload.title || '学习路径').trim(),
    description: typeof payload.description === 'string' ? cleanJsonLikeText(payload.description) : '',
    stages: normalizedStages,
    total_estimated_hours: Number(totalEstimatedHours.toFixed(1))
  }
}

function withSilentError(config = {}) {
  return {
    ...config,
    __silentErrorToast: true
  }
}

async function getPathsRequest(userId, { silent = false } = {}) {
  const data = await api.get(`/path/${userId}`, silent ? withSilentError() : undefined)
  return {
    ...data,
    paths: (data.paths || []).map(normalizeLearningPath)
  }
}

async function getLegacyLearningContext(userId, selection = {}) {
  const [pathsData, subjectsData] = await Promise.all([
    getPathsRequest(userId, { silent: true }),
    api.get('/subjects', withSilentError())
  ])
  const context = buildLegacyLearningContext(pathsData, subjectsData, selection)
  if (selection.path_id != null && (
    String(context.active_path_id) !== String(selection.path_id)
    || context.active_subject !== selection.subject
  )) {
    throw new Error('未找到该学科对应的学习路径，请重新生成。')
  }
  return context
}

async function getLearningContextRequest(userId) {
  try {
    return await api.get(`/users/${userId}/learning-context`, withSilentError())
  } catch (error) {
    if (!shouldUseLegacyLearningContext(error)) throw error
    return getLegacyLearningContext(userId)
  }
}

async function updateLearningContextRequest(userId, payload) {
  try {
    return await api.patch(`/users/${userId}/learning-context`, payload, withSilentError())
  } catch (error) {
    if (!shouldUseLegacyLearningContext(error)) throw error
    return getLegacyLearningContext(userId, payload)
  }
}

api.interceptors.request.use(
  config => {
    const user = JSON.parse(localStorage.getItem('user') || '{}')
    if (user.id) {
      config.params = { ...config.params, user_id: user.id }
    }
    return config
  },
  error => Promise.reject(error)
)

api.interceptors.response.use(
  response => response.data,
  error => {
    const status = error.response?.status
    if (status === 401 && !['/login', '/register'].includes(error.config?.url)) {
      localStorage.removeItem('user')
      if (location.pathname !== '/login') location.assign('/login')
    }
    const rawDetail = error.response?.data?.detail
    const detailText = typeof rawDetail === 'string' ? rawDetail : ''
    let friendlyMessage = detailText || '请求失败'

    if (status === 429) {
      friendlyMessage = 'AI 服务暂时繁忙，请稍后重试'
    }

    if (!error.config?.__silentErrorToast) {
      ElMessage.error(friendlyMessage)
    }
    return Promise.reject(error)
  }
)

export default {
  register: (data) => api.post('/register', data),
  login: (data) => api.post('/login', data),
  getUser: (userId) => api.get(`/users/${userId}`),
  getLearningContext: getLearningContextRequest,
  updateLearningContext: updateLearningContextRequest,

  getQuestions: (params) => api.get('/questions', { params }),
  getQuestion: (id, userId) => api.get(`/questions/${id}`, { params: userId ? { user_id: userId } : undefined }),
  getQuestionFull: (id, userId) => api.get(`/questions/${id}/full`, { params: userId ? { user_id: userId } : undefined }),
  getQuestionBankTree: (userId) => api.get('/question-banks/tree', { params: { user_id: userId } }),
  getQuestionBanks: (userId) => api.get('/question-banks', { params: { user_id: userId } }),
  createQuestionBank: (data) => api.post('/question-banks', data),
  updateQuestionBank: (id, data) => api.patch(`/question-banks/${id}`, data),
  deleteQuestionBank: (id, userId) => api.delete(`/question-banks/${id}`, { params: { user_id: userId } }),
  restoreQuestionBank: (id, data) => api.post(`/question-banks/${id}/restore`, data),
  getQuestionBankTrash: (userId) => api.get('/question-banks/trash', { params: { user_id: userId } }),
  moveQuestionToBank: (questionId, data) => api.post(`/questions/${questionId}/move`, data),
  generateAIQuestions: (data) => api.post('/questions/generate', data, withSilentError()),
  getSubjects: () => api.get('/subjects'),
  getQuestionCategories: () => api.get('/question-categories'),

  submitPractice: (data, userId) => api.post('/practice/submit', data, { params: { user_id: userId } }),
  getPracticeRecord: (recordId, userId) => api.get(`/practice/records/${recordId}`, { params: { user_id: userId } }),
  getPracticeHistory: (userId, params) => api.get(`/practice/history/${userId}`, { params }),
  getPracticeStatistics: (userId) => api.get(`/practice/statistics/${userId}`),
  getLearningAnalytics: (userId, params = {}) => api.get(`/learning-analytics/${userId}`, { params }),
  getLearningDiagnosis: (userId, params = {}) => api.get(`/learning-diagnoses/${userId}`, { params }),
  generateLearningDiagnosis: (userId, data) => api.post(`/learning-diagnoses/${userId}`, data, withSilentError({ timeout: 120000 })),
  getWrongQuestions: (userId, params = {}) => api.get(`/wrong-questions/${userId}`, { params }),
  addWrongQuestionToReview: (wrongId, userId) => api.post(`/wrong-questions/${wrongId}/review`, null, { params: { user_id: userId } }),
  analyzeWrongQuestion: (wrongId, userId) => api.post(`/wrong-questions/${wrongId}/analyze`, null, { params: { user_id: userId } }),
  removeWrongQuestion: (wrongId, userId) => api.delete(`/wrong-questions/${wrongId}`, { params: { user_id: userId } }),
  createReviewTask: (data) => api.post('/review-tasks', data),
  getReviewTasks: (userId, scope = 'today') => api.get(`/review-tasks/${userId}`, { params: { scope } }),
  getReviewTask: (taskId, userId) => api.get(`/review-tasks/task/${taskId}`, { params: { user_id: userId } }),
  checkReviewAnswer: (taskId, data) => api.post(`/review-tasks/task/${taskId}/check`, data),
  submitReview: (taskId, data) => api.post(`/review-tasks/task/${taskId}/submit`, data),

  getLearningProgress: (userId) => api.get(`/progress/${userId}`),
  getRecommendations: (userId, subject) => api.post(`/recommendations/${userId}`, null, { params: { subject } }),
  explainQuestion: (questionId) => api.get(`/explain/${questionId}`, withSilentError()),

  // 多智能体API
  getProfile: (userId) => api.get(`/profile/${userId}`),
  initProfile: (userId) => api.post(`/profile/${userId}/init`),
  profileChat: (userId, message) => api.post(`/profile/${userId}/chat`, { message }),
  updateProfileDimension: (userId, dimension, data) => api.put(`/profile/${userId}/dimensions/${dimension}`, data),
  confirmProfileDimension: (userId, dimension) => api.post(`/profile/${userId}/dimensions/${dimension}/confirm`),
  updateProfileSettings: (userId, data) => api.patch(`/profile/${userId}/settings`, data),
  refreshProfile: (userId) => api.post(`/profile/${userId}/refresh`),
  exportProfile: (userId) => api.get(`/profile/${userId}/export`),
  resetProfile: (userId) => api.post(`/profile/${userId}/reset`),

  tutorStream: (data) => {
    const source = new EventSourcePolyfill ? new EventSourcePolyfill('/api/tutor/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    }) : null
    return source
  },
  tutorStreamFetch: async function* (data, options = {}) {
    const response = await fetch('/api/tutor/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
      signal: options.signal
    })
    if (!response.ok) {
      let detail = '请求失败'
      try {
        const payload = await response.json()
        detail = typeof payload?.detail === 'string'
          ? payload.detail
          : payload?.detail?.message || detail
      } catch {
        try {
          detail = (await response.text()) || detail
        } catch {}
      }
      if (response.status === 429) {
        detail = 'AI 服务暂时繁忙，请稍后重试'
      }
      throw new Error(detail)
    }
    if (!response.body) {
      throw new Error('当前环境不支持流式响应')
    }
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    try {
      while (true) {
        const { done, value } = await readWithIdleTimeout(reader)
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''
        for (const line of lines) {
          if (!line.startsWith('data:')) continue
          const event = parseTutorSseData(line.slice(5))
          if (event.done) return
          if (event.payload) yield event.payload
        }
      }
    } catch (error) {
      try { await reader.cancel() } catch {}
      throw error
    }
    throw new Error('AI 流式响应意外中断，请重新尝试。')
  },
  ensureConversation: (userId, data) => api.post(`/conversations/${userId}/ensure`, data),
  getConversation: (userId, params) => api.get(`/conversations/${userId}`, { params }),
  getConversationList: (userId, params = {}) => api.get(`/conversations/${userId}/list`, { params }),
  clearConversationHistory: (userId, params) => api.delete(`/conversations/${userId}`, withSilentError({ params })),
  createTutorKnowledgeCard: (data) => api.post('/tutor/knowledge-cards', data),
  getTutorKnowledgeCards: (userId, params = {}) => api.get('/tutor/knowledge-cards', { params: { user_id: userId, ...params } }),
  deleteTutorKnowledgeCard: (cardId, userId) => api.delete(`/tutor/knowledge-cards/${cardId}`, { params: { user_id: userId } }),
  uploadTutorAttachment: (file, userId, subject = '') => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('user_id', userId)
    formData.append('subject', subject)
    return api.post('/tutor/attachments', formData, { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 120000 })
  },
  getTutorAttachments: (userId) => api.get(`/tutor/attachments/${userId}`),
  deleteTutorAttachment: (attachmentId, userId) => api.delete(`/tutor/attachments/${attachmentId}`, { params: { user_id: userId } }),

  getKnowledgeTree: (questionId, userId) => api.get(`/knowledge-trees/questions/${questionId}`, { params: { user_id: userId } }),
  createKnowledgeCard: (data) => api.post('/knowledge-trees/cards', data, withSilentError()),
  getKnowledgeCard: (cardId, userId) => api.get(`/knowledge-cards/${cardId}`, { params: { user_id: userId } }),
  getKnowledgeCardMessages: (cardId, userId) => api.get(`/knowledge-cards/${cardId}/messages`, { params: { user_id: userId } }),
  updateKnowledgeCard: (cardId, data, userId) => api.patch(`/knowledge-cards/${cardId}`, data, { params: { user_id: userId } }),
  refreshKnowledgeCardSummary: (cardId, userId) => api.post(`/knowledge-cards/${cardId}/summary`, null, { params: { user_id: userId } }),
  updateKnowledgeTreeLastViewed: (questionId, cardId, userId) => api.post(
    `/knowledge-trees/questions/${questionId}/last-viewed`, { card_id: cardId }, { params: { user_id: userId } }
  ),
  deleteKnowledgeCard: (cardId, userId) => api.delete(`/knowledge-cards/${cardId}`, withSilentError({ params: { user_id: userId } })),
  knowledgeCardStream: async function* (cardId, data, userId) {
    const response = await fetch(`/api/knowledge-cards/${cardId}/messages?user_id=${encodeURIComponent(userId)}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    })
    if (!response.ok || !response.body) {
      let detail = '追问失败，请稍后重试'
      try { detail = (await response.json())?.detail || detail } catch {}
      throw new Error(detail)
    }
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        const payload = line.slice(6)
        if (payload === '[DONE]') return
        try { yield JSON.parse(payload) } catch {}
      }
    }
  },

  // Spark PPT v2 creates a task and then polls for the generated file.
  generateResource: (data) => api.post('/resources/generate', data, withSilentError({ timeout: 300000 })),
  getResourceContext: (userId, params = {}) => api.get(`/resources/context/${userId}`, withSilentError({ params })),
  getUserResources: (userId, params) => api.get(`/resources/${userId}`, { params }),
  getResourceDetail: (resourceId, userId) => api.get(`/resources/detail/${resourceId}`, { params: { user_id: userId } }),
  downloadPresentation: (resourceId, userId) => api.get(`/resources/${resourceId}/presentation`, {
    params: { user_id: userId }, responseType: 'blob', timeout: 120000
  }),
  updateResourceProgress: (resourceId, data) => api.post(`/resources/${resourceId}/progress`, data, withSilentError()),
  deleteResource: (resourceId, userId) => api.delete(`/resources/${resourceId}`, withSilentError({ params: { user_id: userId } })),
  getResourceTrash: (userId) => api.get(`/resources/trash/${userId}`),
  restoreResource: (resourceId, userId) => api.post(`/resources/${resourceId}/restore`, { user_id: userId }, withSilentError()),
  purgeResource: (resourceId, userId) => api.delete(`/resources/${resourceId}/purge`, withSilentError({ params: { user_id: userId } })),
  permanentlyDeleteResource: (resourceId, userId) => api.delete(`/resources/${resourceId}/permanent`, withSilentError({ params: { user_id: userId } })),
  getWorkflowLogs: (workflowId, userId) => api.get(`/workflows/${workflowId}`, { params: { user_id: userId } }),

  planPath: async (data) => normalizeLearningPath(await api.post('/path/plan', data)),
  getDirectoryLearningPath: async (userId, directoryId) => normalizeLearningPath(
    await api.get(`/path/plan/${userId}`, withSilentError({ params: { directory_id: directoryId } }))
  ),
  reorderLearningPathStages: (pathId, data) => api.put(`/path/plan/${pathId}/stages/reorder`, data),
  createLearningPathTask: (pathId, data) => api.post(`/path/plan/${pathId}/tasks`, data),
  updateLearningPathTask: (pathId, taskId, data) => api.put(`/path/plan/${pathId}/tasks/${taskId}`, data),
  deleteLearningPathTask: (pathId, taskId, userId) => api.delete(
    `/path/plan/${pathId}/tasks/${taskId}`, { params: { user_id: userId } }
  ),
  getPaths: (userId) => getPathsRequest(userId),
  advancePath: (pathId, data) => api.post(`/path/${pathId}/advance`, data, withSilentError()),
  getStageProgress: (pathId, stageIndex, userId) =>
    api.get(`/path/${pathId}/stage/${stageIndex}/progress`, { params: { user_id: userId } }),
  prepareStagePack: (pathId, stageIndex, data) =>
    api.post(`/path/${pathId}/stage/${stageIndex}/prepare`, data),
  completeStage: (pathId, stageIndex, data) =>
    api.post(`/path/${pathId}/stage/${stageIndex}/complete`, data),
  startStageAssessment: (pathId, stageIndex, data) =>
    api.post(`/path/${pathId}/stage/${stageIndex}/assessment/start`, data, withSilentError()),
  recordStageAssessmentAnswer: (attemptId, questionId, data) =>
    api.post(`/assessment/${attemptId}/questions/${questionId}/attempt`, data, withSilentError()),
  submitStageAssessment: (attemptId, data) =>
    api.post(`/assessment/${attemptId}/submit`, data, withSilentError()),
  getDueMasteryReviews: (userId) => api.get('/reviews/due', { params: { user_id: userId } }),

  evaluateLearning: (data) => api.post('/evaluate', data),
  getEvaluations: (userId, params) => api.get(`/evaluations/${userId}`, { params }),

  // 学习资料导入
  importQuestions: (data, userId) => api.post('/import/questions', data, { params: { user_id: userId } }),
  importFile: (file, userId, subject = '', difficulty = '') => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('user_id', userId)
    if (subject) formData.append('subject', subject)
    if (difficulty) formData.append('difficulty', difficulty)
    return api.post('/import/file', formData, { headers: { 'Content-Type': 'multipart/form-data' } })
  },
  getImportHistory: (userId) => api.get(`/import/history/${userId}`),
  deleteImportRecord: (recordId, userId) => api.delete(`/import/${recordId}`, withSilentError({ params: { user_id: userId } })),
  getImportTemplate: () => api.get('/import/template'),

  importMaterial: (file, userId, subject, title = '', sourceUrl = '') => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('user_id', userId)
    formData.append('subject', subject)
    formData.append('title', title)
    formData.append('source_url', sourceUrl)
    return api.post('/materials/import', formData, { headers: { 'Content-Type': 'multipart/form-data' } })
  },
  getMaterials: (userId, params) => api.get(`/materials/${userId}`, { params }),
  getMaterialDetail: (materialId, userId) => api.get(`/materials/detail/${materialId}`, { params: { user_id: userId } }),
  deleteMaterial: (materialId, userId) => api.delete(`/materials/${materialId}`, withSilentError({ params: { user_id: userId } })),
  searchKnowledge: (data) => api.post('/knowledge/search', data),

  getXfyunStatus: () => api.get('/integrations/xfyun/status'),
  uploadKnowledgeDocument: (file, userId, processingModel) => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('user_id', userId)
    if (processingModel) formData.append('processing_model', processingModel)
    return api.post('/knowledge/documents', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000
    })
  },
  getKnowledgeDocuments: (userId, params = {}) =>
    api.get('/knowledge/documents', { params: { ...params, user_id: userId } }),
  getKnowledgeDocument: (documentId, userId) =>
    api.get(`/knowledge/documents/${documentId}`, { params: { user_id: userId } }),
  getKnowledgeJob: (jobId, userId) =>
    api.get(`/knowledge/jobs/${jobId}`, { params: { user_id: userId } }),
  retryKnowledgeJob: (jobId, userId, processingModel) =>
    api.post(`/knowledge/jobs/${jobId}/retry`, null, {
      params: { user_id: userId, processing_model: processingModel || undefined }
    }),
  confirmKnowledgeSubject: (documentId, userId, subject) =>
    api.post(`/knowledge/documents/${documentId}/subject/confirm`, { user_id: userId, subject }),
  updateKnowledgeSubject: (documentId, userId, subject) =>
    api.patch(`/knowledge/documents/${documentId}/subject`, { user_id: userId, subject }),
  getKnowledgeSubjectCategories: () => api.get('/knowledge/subject-categories'),
  getKnowledgeGraph: (documentId, userId) =>
    api.get(`/knowledge/documents/${documentId}/graph`, { params: { user_id: userId } }),
  getKnowledgeGraphAnnotations: (userId, courseKey) =>
    api.get(`/knowledge-graph/${userId}/annotations`, { params: { course_key: courseKey } }),
  saveKnowledgeGraphAnnotation: (userId, data) =>
    api.post(`/knowledge-graph/${userId}/annotations`, data),
  deleteKnowledgeDocument: (documentId, userId) =>
    api.delete(`/knowledge/documents/${documentId}`, withSilentError({ params: { user_id: userId } })),
  streamKnowledgeChat: async function* (data) {
    const response = await fetch('/api/knowledge/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    })
    if (!response.ok || !response.body) {
      let message = '知识问答暂时不可用'
      try { message = (await response.json())?.detail || message } catch {}
      throw new Error(message)
    }
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        try { yield JSON.parse(line.slice(6)) } catch {}
      }
    }
  }
}
