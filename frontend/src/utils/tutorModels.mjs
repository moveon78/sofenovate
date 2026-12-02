import { resolveKnowledgeModel } from './knowledgeModels.mjs'

export function resolveTutorModel(status = {}, savedModel = '') {
  const configured = (status.spark_models || [])
    .filter(item => item?.configured)
    .map(item => item.id)
  const advancedConfigured = configured.includes('spark-x-flash') || configured.includes('spark-x')
  if (savedModel === 'hybrid' && configured.includes('lite') && advancedConfigured) {
    return 'hybrid'
  }
  if (savedModel && configured.includes(savedModel)) return savedModel
  const defaultModel = status.default_ai_model || status.default_spark_model
  if (defaultModel === 'deepseek' && configured.includes('deepseek')) return 'deepseek'
  if (!savedModel && configured.includes('lite') && advancedConfigured) {
    return 'hybrid'
  }
  return resolveKnowledgeModel(status, savedModel)
}

export function withTutorModel(payload, model) {
  return { ...payload, processing_model: model }
}
