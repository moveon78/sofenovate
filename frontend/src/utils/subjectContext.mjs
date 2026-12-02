function hasValue(value) {
  return value !== undefined && value !== null && String(value).trim() !== ''
}

function sameId(left, right) {
  return hasValue(left) && hasValue(right) && String(left) === String(right)
}

function sameSubject(left, right) {
  return hasValue(left) && hasValue(right) && String(left) === String(right)
}

function findPath(paths, subject, pathId) {
  if (!Array.isArray(paths) || !hasValue(subject) || !hasValue(pathId)) return null
  return paths.find((path) => (
    sameSubject(path?.subject, subject) && sameId(path?.id, pathId)
  )) || null
}

export function resolveActivePath(paths, backendContext = {}, routeQuery = {}) {
  if (!Array.isArray(paths)) return null

  const routePath = findPath(paths, routeQuery.subject, routeQuery.path_id)
  if (routePath) return routePath

  const backendPath = findPath(
    paths,
    backendContext.active_subject,
    backendContext.active_path_id
  )
  if (backendPath) return backendPath

  return paths.find((path) => path?.status === 'active' && hasValue(path.subject)) || null
}

export function subjectNeedsSetup(subject, availableSubjects = []) {
  if (!hasValue(subject) || !Array.isArray(availableSubjects)) return true
  const option = availableSubjects.find((item) => sameSubject(item?.subject, subject))
  if (!option) return true
  return !hasValue(option.path_id ?? option.id)
}

export function buildSubjectQuery(activePath, extraQuery = {}) {
  const query = { ...extraQuery }
  if (!activePath) return query

  if (hasValue(activePath.subject)) query.subject = String(activePath.subject)
  if (hasValue(activePath.id)) query.path_id = String(activePath.id)
  return query
}
