export const KNOWLEDGE_STAGES = [
  'queued',
  'uploading',
  'parsing',
  'summarizing',
  'chunking',
  'classifying',
  'assigning_repository',
  'vectorizing',
  'analyzing',
  'generating_resources',
  'generating_graph',
  'publishing',
  'ready'
]

const STAGE_META = {
  queued: { label: '等待处理', progress: 0, tone: 'muted' },
  uploading: { label: '正在上传至讯飞知识库', progress: 8, tone: 'processing' },
  parsing: { label: '正在解析文档与识别版面', progress: 18, tone: 'processing' },
  summarizing: { label: '正在生成文档概要', progress: 30, tone: 'processing' },
  chunking: { label: '正在优化知识分段', progress: 42, tone: 'processing' },
  classifying: { label: 'AI 正在识别资料科目', progress: 45, tone: 'processing' },
  awaiting_subject_confirmation: { label: '等待确认科目', progress: 48, tone: 'attention' },
  assigning_repository: { label: '正在归入科目知识库', progress: 51, tone: 'processing' },
  vectorizing: { label: '正在构建向量索引', progress: 55, tone: 'processing' },
  analyzing: { label: '正在深度分析知识结构', progress: 68, tone: 'processing' },
  generating_resources: { label: '正在生成学习资料与练习题', progress: 78, tone: 'processing' },
  generating_graph: { label: '正在构建知识图谱', progress: 88, tone: 'processing' },
  publishing: { label: '正在同步到平台学习功能', progress: 96, tone: 'processing' },
  ready: { label: '学习资料已就绪', progress: 100, tone: 'success' }
}

export function stageIndex(stage = 'queued') {
  const index = KNOWLEDGE_STAGES.indexOf(stage)
  return index >= 0 ? index : 0
}

export function jobPresentation(job = {}) {
  if (job.stage === 'failed' || job.status === 'failed') {
    return {
      label: job.error_summary || '处理失败',
      progress: Number(job.progress || 0),
      tone: 'error',
      retryable: Boolean(job.retryable)
    }
  }
  const meta = STAGE_META[job.stage] || STAGE_META.queued
  return {
    label: meta.label,
    progress: Number(job.progress ?? meta.progress),
    tone: meta.tone,
    retryable: false
  }
}

export function isKnowledgeJobActive(job = {}) {
  return Boolean(job.stage) && !['awaiting_subject_confirmation', 'ready', 'failed'].includes(job.stage) && job.status !== 'awaiting_input' && job.status !== 'completed' && job.status !== 'failed'
}
