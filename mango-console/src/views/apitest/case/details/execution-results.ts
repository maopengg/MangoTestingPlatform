import type { JsonValue } from '@/types/apitest/case'
import type { ExecutionResultData, ExecutionResultStep } from './types'

function isExecutionResultStep(value: JsonValue): value is ExecutionResultStep & typeof value {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false
  const { id, status, error_message: errorMessage } = value
  return (
    (typeof id === 'string' || typeof id === 'number') &&
    (status === undefined || typeof status === 'number') &&
    (errorMessage == null || typeof errorMessage === 'string')
  )
}

export function readCaseExecutionResult(value: JsonValue | undefined): ExecutionResultData | null {
  if (Array.isArray(value)) return { steps: value.filter(isExecutionResultStep) }
  if (!value || typeof value !== 'object') return null
  const { steps, trace_id: traceId, test_time: testTime } = value
  return {
    ...value,
    steps: Array.isArray(steps) ? steps.filter(isExecutionResultStep) : [],
    trace_id: typeof traceId === 'string' ? traceId : undefined,
    test_time: typeof testTime === 'string' ? testTime : undefined,
  }
}

export function latestScenarioAttempts(steps: Record<string, unknown>[]) {
  const latest = new Map<string, Record<string, unknown>>()
  steps.forEach((step, index) => {
    const key = step.parameter_id == null ? `legacy-${index}` : `${step.id}-${step.parameter_id}`
    const previous = latest.get(key)
    if (!previous || Number(step.retry_index || 0) >= Number(previous.retry_index || 0)) {
      latest.set(key, step)
    }
  })
  return [...latest.values()]
}
