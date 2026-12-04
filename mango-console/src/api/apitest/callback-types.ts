import type { ApiAssertionResult } from '@/types/apitest/case-parameter'

type Id = number | string
interface CallbackPageQuery {
  case_id: Id
  page?: number
  page_size?: number
}
export interface ApiCallbackResultsQuery extends CallbackPageQuery {
  trace_id?: string
  run_id?: Id
  trigger_step_key?: string
}
export interface ApiCallbackDeliveriesQuery extends CallbackPageQuery {
  run_id: Id
  delivery_id?: Id
}
export interface ApiCallbackPage<T> {
  items: T[]
  count: number
  page: number
  page_size: number
}
export interface ApiCallbackCheckDefinition {
  key: string
  type: string
  source: string
  field: string
}
export interface ApiCallbackRun {
  id: number
  name: string
  status: string
  check_definitions: ApiCallbackCheckDefinition[]
  mock_name: string
  error_message: string | null
  events: number
  deliveries: number
  started_at: string
  deadline: string
  finished_at: string | null
  wait_ms: number | null
}
export interface ApiCallbackDelivery {
  id: number
  trace_id: string
  event_id: string
  received_at: string
  passed: boolean
  response_status: number
  checks: Array<{
    key: string
    type?: string
    source?: string
    field?: string
    passed: boolean
    diagnostic?: boolean
    message?: string
    assertions?: ApiAssertionResult[]
  }>
  body_length: number
  body_sha256: string
  evidence_complete: boolean
  evidence_expired: boolean
}
export interface ApiCallbackDeliveryEvidence extends ApiCallbackDelivery {
  headers: Record<string, string>
  raw_body: string
  business_body: string
}

export interface ApiCallbackCheck {
  key: string
  type: string
  source: string
  field: string
  operator: string
  expected: unknown
  expected_text?: string
  general_editor?: boolean
  assertions?: Array<{
    group_name?: string
    group_logic?: string
    method: string
    value: Partial<import('@/types/apitest/case-parameter').ApiGeneralAssertionValue>
  }>
}
export interface ApiCallbackRule {
  key: string
  name: string
  enabled: boolean
  trigger_step_key: string
  mock_config_id: number
  correlation: { source: string; field: string; expected: { cache_key: string } }
  timeout_seconds: number
  observation_seconds: number
  max_deliveries: number
  min_deliveries: number
  min_retry_interval_ms: number
  max_retry_interval_ms: number | null
  events: { mode: string; count: number }
  event_id_source: string
  event_id_field: string
  delivery_policy: string
  response_mode: string
  failure_status: number
  checks: ApiCallbackCheck[]
}
