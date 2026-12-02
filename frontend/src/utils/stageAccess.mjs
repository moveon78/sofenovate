export function canAccessStage(stageIndex, currentStageIndex) {
  return Number(stageIndex) >= 1 && Number(stageIndex) <= Number(currentStageIndex)
}

export function normalizeAccessibleStageIndex(requestedIndex, currentStageIndex, stageCount) {
  const current = Math.max(1, Math.min(Number(currentStageIndex) || 1, Number(stageCount) || 1))
  const requested = Number(requestedIndex)
  return canAccessStage(requested, current) ? requested : current
}

export function shouldPrepareStage(stageIndex, currentStageIndex) {
  return Number(stageIndex) === Number(currentStageIndex)
}

export function shouldAutoPrepareStage(progress, stageIndex, currentStageIndex) {
  if (!shouldPrepareStage(stageIndex, currentStageIndex)) return false
  const planned = Math.max(
    0,
    Number(progress?.lecture_plan?.planned_count || progress?.completion?.required_lectures || 0)
  )
  const ready = Math.max(
    Number(progress?.lecture_plan?.ready_count || 0),
    Array.isArray(progress?.resources) ? progress.resources.length : 0
  )
  return planned > 0 && ready < planned
}

export function shouldShowManualResourceGenerator(hasCanonicalStageContext) {
  return !Boolean(hasCanonicalStageContext)
}
