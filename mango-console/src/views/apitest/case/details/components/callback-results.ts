import type { ApiAssertionResult } from '@/types/apitest/case-parameter'
import type { ApiOption } from '@/api/option-response'
import type { CallbackRuleDraft } from '../types'

interface CallbackCheckDefinition {
  key: string
  type?: string
  source?: string
  field?: string
}

interface CallbackResultCheck {
  key: string
  type?: string
  source?: string
  field?: string
  passed: boolean
  diagnostic?: boolean
  message: string
  assertions?: ApiAssertionResult[]
}

interface CallbackResultDelivery {
  id: number
  event_id: string
  received_at: string
  checks: CallbackResultCheck[]
}

interface CallbackResultRun {
  id: number
  name: string
  rule_key: string
  status: number | string
  error_message: string
  events: unknown
  deliveries: unknown
  delivery_results: CallbackResultDelivery[]
  trigger_step_key?: string
  check_definitions?: CallbackCheckDefinition[]
}

interface CallbackAssertionContext {
  run_id: number
  run_status: number | string
  rule_key: string
  events: unknown
  deliveries: unknown
  check_key?: string
  check_type?: string
  source?: string
  field?: string
  passed?: boolean
  diagnostic?: boolean
  delivery_id?: number
  event_id?: string
  received_at?: string
  assertions?: ApiAssertionResult[]
}

type CallbackAssertionItem = ApiAssertionResult & { callback?: CallbackAssertionContext }

// 新结果只从 steps[].ass 读取；旧归档保留只读兼容，不再双写检查明细。
export function callbackResultsFromAssertions(
  assertions: CallbackAssertionItem[],
  legacyRuns: CallbackResultRun[] = []
): CallbackResultRun[] {
  const callbackAssertions = (assertions || []).filter((item) => item.callback)
  if (!callbackAssertions.length) return legacyRuns
  const runs = callbackAssertions
    .filter((item) => item.callback.run_status)
    .map((item) => ({
      id: item.callback.run_id,
      name: item.group_name,
      rule_key: item.callback.rule_key,
      status: item.callback.run_status,
      error_message: item.status === 1 ? '' : item.ass_msg,
      events: item.callback.events,
      deliveries: item.callback.deliveries,
      delivery_results: [] as CallbackResultDelivery[],
    })) as CallbackResultRun[]
  for (const item of callbackAssertions) {
    const context = item.callback
    if (!context.check_key) continue
    const run = runs.find((value) => value.id === context.run_id)
    if (!run) continue
    let delivery = run.delivery_results.find((value) => value.id === context.delivery_id)
    if (!delivery) {
      delivery = {
        id: context.delivery_id,
        event_id: context.event_id,
        received_at: context.received_at,
        checks: [],
      }
      run.delivery_results.push(delivery)
    }
    delivery.checks.push({
      key: context.check_key,
      type: context.check_type,
      source: context.source,
      field: context.field,
      passed: context.passed,
      diagnostic: context.diagnostic,
      message: item.ass_msg,
      assertions: context.assertions,
    })
  }
  return runs
}

export function callbackResultsForScenario(
  result: Record<string, unknown>,
  stepId: unknown,
  scenarioId: unknown,
  rules: CallbackRuleDraft[]
): CallbackResultRun[] {
  const steps = Array.isArray(result?.steps)
    ? (result.steps as Array<Record<string, unknown>>)
    : []
  const executed = steps.some(
    (step) =>
      String(step.id) === String(stepId) &&
      (String(step.parameter_id) === String(scenarioId) ||
        (Array.isArray(step.parameters) &&
          (step.parameters as Array<Record<string, unknown>>).some(
            (parameter) => String(parameter.id) === String(scenarioId)
          )))
  )
  if (!stepId || !scenarioId || !executed) return []
  const key = `step-${stepId}`
  const ruleKeys = new Set(
    rules.filter((rule) => rule.trigger_step_key === key).map((rule) => rule.key)
  )
  return (Array.isArray(result.callback_results)
    ? (result.callback_results as CallbackResultRun[])
    : []
  ).filter(
    (run) => (run.trigger_step_key ? run.trigger_step_key === key : ruleKeys.has(run.rule_key))
  )
}

export function callbackAssertionCount(runs: CallbackResultRun[]): number {
  return runs.reduce(
    (total, run) =>
      total +
      Math.max(
        1,
        (run.delivery_results || []).reduce(
          (count: number, delivery: CallbackResultDelivery) =>
            count + (delivery.checks || []).length,
          0
        )
      ),
    0
  )
}

export function callbackCheckRows(run: CallbackResultRun) {
  return (run.delivery_results || []).flatMap((delivery: CallbackResultDelivery) =>
    (delivery.checks || []).map(
      (check: CallbackResultCheck, index: number) => {
        const definition = (run.check_definitions || []).find(
          (item: CallbackCheckDefinition) => item.key === check.key
        )
        return {
          ...check,
          ...(!check.type && definition?.type && { type: definition.type }),
          ...(!check.source && definition?.source && { source: definition.source }),
          ...(!check.field && definition?.field && { field: definition.field }),
          rowKey: `${delivery.id}-${index}`,
          deliveryId: delivery.id,
          eventId: delivery.event_id,
          receivedAt: delivery.received_at,
        }
      }
    )
  )
}

export function callbackCheckPresentation(
  check: CallbackResultCheck,
  enums: Record<string, ApiOption[]>
) {
  const type = enums.api_callback_check_type?.find((item) => item.value === check.type)?.label
  const source = enums.api_callback_source?.find((item) => item.value === check.source)?.label
  const methods = [
    ...new Set(
      (check.assertions || [])
        .filter((item: ApiAssertionResult) => item.source_type !== 'assertion_group')
        .map((item: ApiAssertionResult) => item.method)
        .filter(Boolean)
    ),
  ]
  const requirements: Record<string, string> = {
    json_compact: 'JSON 不含格式化换行和多余空格',
    lark_signature: '按收到的原始正文验证 X-Lark-Signature',
    lark_compact_signature_simulation: '模拟压紧正文后验签，仅诊断',
  }
  return {
    title: type || (check.type ? '回调检查' : '历史检查项'),
    target: check.field || source || '检查对象未归档',
    source: check.field ? source : '',
    requirement: requirements[check.type] || methods.join('；') || '断言要求未归档',
    missingDefinition: !check.type,
  }
}

export function callbackNeedsDefinitions(run: CallbackResultRun): boolean {
  return callbackCheckRows(run).some((check: CallbackResultCheck) => !check.type)
}

export const callbackCheckResultColumns = [
  { title: '检查项', slotName: 'check', width: 210 },
  { title: '检查对象', slotName: 'target', width: 220 },
  { title: '断言要求', slotName: 'requirement', width: 260 },
  { title: '结果', slotName: 'status', width: 80, align: 'center' },
  { title: '结果说明', slotName: 'message', width: 220 },
] as Array<Record<string, unknown>>
