export function knowledgeModelPreferenceKey(userId) {
  return `knowledge-model-v3:${userId || 'guest'}`
}

export function resolveKnowledgeModel(status = {}, savedModel = '') {
  const configured = (status.spark_models || [])
    .filter((item) => item?.configured)
    .map((item) => item.id)
  if (configured.includes(savedModel)) return savedModel
  const defaultModel = status.default_ai_model || status.default_spark_model
  if (defaultModel === 'deepseek' && configured.includes('deepseek')) return 'deepseek'
  if (configured.includes('hybrid')) return 'hybrid'
  if (configured.includes(defaultModel)) return defaultModel
  if (configured.includes('lite')) return 'lite'
  return configured[0] || ''
}

export function knowledgeModelLabel(model) {
  if (model === 'deepseek') return 'DeepSeek'
  if (model === 'hybrid') return '智能混合'
  if (model === 'lite') return 'Lite'
  if (model === 'spark-x-flash') return 'X2-Flash'
  if (model === 'spark-x') return 'X2'
  return model || '未选择'
}
