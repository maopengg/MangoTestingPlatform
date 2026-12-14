import type { EditingConfigurationMap } from '@/api/system/reports/execution-result-types'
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

function readResult(value: JsonValue | undefined): ExecutionResultData | null {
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

function resultRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === 'object' && !Array.isArray(value)
}

export function readCaseExecutionResult(
  value: JsonValue | undefined,
  editingMap?: EditingConfigurationMap
): ExecutionResultData | null {
  const result = readResult(value)
  if (!result || !editingMap) return result

  const { step_ids: stepIds, parameter_ids: parameterIds } = editingMap
  const steps = (result.steps ?? []).flatMap((step) => {
    const id = stepIds[String(step.id)]
    if (!id) return []
    const mapped: ExecutionResultStep = { ...step, id }
    if (step.parameter_id != null) {
      const parameterId = parameterIds[String(step.parameter_id)]
      if (!parameterId) return []
      mapped.parameter_id = parameterId
    }
    if (Array.isArray(step.parameters)) {
      mapped.parameters = step.parameters.filter(resultRecord).flatMap((parameter) => {
        const parameterId = parameterIds[String(parameter.id)]
        return parameterId ? [{ ...parameter, id: parameterId }] : []
      })
    }
    return [mapped]
  })
  const callbackResults: unknown = result.callback_results
  if (!Array.isArray(callbackResults)) return { ...result, steps }
  return {
    ...result,
    steps,
    callback_results: callbackResults.filter(resultRecord).flatMap((run) => {
      const key = run.trigger_step_key
      if (typeof key !== 'string' || !key.startsWith('step-')) return [run]
      const stepId = stepIds[key.slice('step-'.length)]
      return stepId ? [{ ...run, trigger_step_key: `step-${stepId}` }] : []
    }),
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
