export const TUTOR_IDLE_TIMEOUT_MS = 45_000

export function parseTutorSseData(data) {
  const value = String(data || '').trim()
  if (value === '[DONE]') return { done: true, payload: null }

  let payload
  try {
    payload = JSON.parse(value)
  } catch {
    return { done: false, payload: null }
  }

  if (payload?.error) {
    const error = new Error(String(payload.error))
    error.retryable = Boolean(payload.retryable)
    error.code = payload.code ?? null
    throw error
  }
  return { done: false, payload }
}

export async function readWithIdleTimeout(reader, timeoutMs = TUTOR_IDLE_TIMEOUT_MS) {
  let timer
  try {
    return await Promise.race([
      reader.read(),
      new Promise((_, reject) => {
        timer = setTimeout(
          () => reject(new Error('AI 响应等待超时，请重新尝试。')),
          timeoutMs
        )
      })
    ])
  } finally {
    if (timer) clearTimeout(timer)
  }
}
