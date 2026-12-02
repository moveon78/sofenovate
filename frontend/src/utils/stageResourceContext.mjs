function resourceKey(value) {
  return String(value ?? '')
}


export function partitionStageResources(resources = [], stageResourceIds = []) {
  const byId = new Map(resources.map((item) => [resourceKey(item.id), item]))
  const required = stageResourceIds
    .map((id) => byId.get(resourceKey(id)))
    .filter(Boolean)
  const requiredIds = new Set(required.map((item) => resourceKey(item.id)))

  return {
    required,
    otherOngoing: resources.filter(
      (item) => item.learning_status !== 'completed' && !requiredIds.has(resourceKey(item.id))
    ),
    otherCompleted: resources.filter(
      (item) => item.learning_status === 'completed' && !requiredIds.has(resourceKey(item.id))
    )
  }
}
