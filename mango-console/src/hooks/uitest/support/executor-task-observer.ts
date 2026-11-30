const STORAGE_PREFIX = 'mango:executor-task:'
const MAX_OBSERVATION_AGE_MS = 24 * 60 * 60 * 1000

export interface ExecutorTaskObservation {
  taskId: string | number
  businessType?: string
  businessId?: string | number
  meta?: Record<string, unknown>
  savedAt?: number
  [key: string]: unknown
}

function storageAvailable() {
  return typeof window !== 'undefined' && window.sessionStorage
}

function storageKey(scope: string, businessId: string | number = '') {
  return `${STORAGE_PREFIX}${String(scope || '')}:${String(businessId ?? '')}`
}

export function saveExecutorTaskObservation(scope: string, businessId: string | number, observation: ExecutorTaskObservation): boolean {
  if (!storageAvailable() || !scope || !observation?.taskId) return false
  const value = {
    ...observation,
    taskId: String(observation.taskId),
    businessId: String(businessId ?? ''),
    savedAt: Date.now(),
  }
  window.sessionStorage.setItem(storageKey(scope, businessId), JSON.stringify(value))
  return true
}

export function loadExecutorTaskObservation(scope: string, businessId: string | number): ExecutorTaskObservation | null {
  if (!storageAvailable() || !scope) return null
  const key = storageKey(scope, businessId)
  const text = window.sessionStorage.getItem(key)
  if (!text) return null
  try {
    const value = JSON.parse(text)
    if (!value?.taskId) throw new Error('invalid task observation')
    if (!value.savedAt || Date.now() - Number(value.savedAt) > MAX_OBSERVATION_AGE_MS) {
      throw new Error('expired task observation')
    }
    return value
  } catch (_error) {
    window.sessionStorage.removeItem(key)
    return null
  }
}

export function clearExecutorTaskObservation(scope: string, businessId: string | number, taskId: string | number = ''): void {
  if (!storageAvailable() || !scope) return
  const key = storageKey(scope, businessId)
  if (taskId) {
    const current = loadExecutorTaskObservation(scope, businessId)
    if (current && String(current.taskId) !== String(taskId)) return
  }
  window.sessionStorage.removeItem(key)
}
