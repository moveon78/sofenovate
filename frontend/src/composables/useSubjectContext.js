import { computed, ref } from 'vue'

const context = ref(null)
const loading = ref(false)
const switching = ref(false)
const error = ref(null)
const loadedUserId = ref(null)
let operationEpoch = 0
let inFlightLoad = null

const currentSubject = computed(() => (
  context.value?.active_subject || context.value?.current_path?.subject || ''
))

const currentPath = computed(() => context.value?.current_path || null)

const subjectOptions = computed(() => {
  const available = context.value?.available_subjects
  if (Array.isArray(available) && available.length) return available
  return (context.value?.paths || []).map((path) => ({
    subject: path.subject,
    path_id: path.id,
    title: path.title,
    status: path.status
  }))
})

function loadContext(api, userId, { force = false } = {}) {
  if (
    !force &&
    inFlightLoad?.epoch === operationEpoch &&
    inFlightLoad.userId === userId
  ) {
    return inFlightLoad.promise
  }
  if (
    !force &&
    !loading.value &&
    !switching.value &&
    loadedUserId.value === userId &&
    context.value
  ) {
    return Promise.resolve(context.value)
  }

  const epoch = ++operationEpoch
  inFlightLoad = null
  loading.value = true
  switching.value = false
  error.value = null
  if (loadedUserId.value !== userId) {
    context.value = null
    loadedUserId.value = null
  }

  let request
  try {
    request = api.getLearningContext(userId)
  } catch (loadError) {
    request = Promise.reject(loadError)
  }

  const promise = Promise.resolve(request)
    .then(
      (nextContext) => {
        if (epoch === operationEpoch) {
          context.value = nextContext
          loadedUserId.value = userId
        }
        return nextContext
      },
      (loadError) => {
        if (epoch === operationEpoch) error.value = loadError
        throw loadError
      }
    )
    .finally(() => {
      if (epoch !== operationEpoch) return
      loading.value = false
      if (inFlightLoad?.epoch === epoch) inFlightLoad = null
    })

  inFlightLoad = { epoch, userId, promise }
  return promise
}

function switchContext(api, userId, payload) {
  const epoch = ++operationEpoch
  inFlightLoad = null
  loading.value = false
  switching.value = true
  error.value = null
  if (loadedUserId.value !== null && loadedUserId.value !== userId) {
    context.value = null
    loadedUserId.value = null
  }

  let request
  try {
    request = api.updateLearningContext(userId, payload)
  } catch (switchError) {
    request = Promise.reject(switchError)
  }

  return Promise.resolve(request)
    .then(
      (nextContext) => {
        if (epoch === operationEpoch) {
          context.value = nextContext
          loadedUserId.value = userId
        }
        return nextContext
      },
      (switchError) => {
        if (epoch === operationEpoch) error.value = switchError
        throw switchError
      }
    )
    .finally(() => {
      if (epoch === operationEpoch) switching.value = false
    })
}

function resetContext() {
  operationEpoch += 1
  inFlightLoad = null
  context.value = null
  loading.value = false
  switching.value = false
  error.value = null
  loadedUserId.value = null
}

export function useSubjectContext() {
  return {
    context,
    loading,
    switching,
    error,
    loadedUserId,
    currentSubject,
    currentPath,
    subjectOptions,
    loadContext,
    switchContext,
    resetContext
  }
}
