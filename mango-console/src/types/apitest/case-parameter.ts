import type { ApiKeyValueItem, JsonObject, JsonValue } from '@/types/apitest/case'

export interface ApiJsonPathAssertionItem {
  assertion_type?: 'jsonpath' | 'regex' | 'cache'
  group_name?: string
  group_logic?: 'AND' | 'OR'
  actual: string
  method: string
  expect: unknown | null
}

export interface ApiSqlAssertionItem {
  actual: string
  method: string
  expect: string
  datasource_alias: number | null
}

export interface ApiGeneralAssertionParameter {
  d: boolean
  f: string
  n: string
  p: string
  v: string
}

export interface ApiGeneralAssertionValue {
  label?: string | null
  value: string
  parameter: ApiGeneralAssertionParameter[]
}

export interface ApiGeneralAssertionItem {
  group_name?: string
  group_logic?: 'AND' | 'OR'
  method: string
  value: ApiGeneralAssertionValue
}

export interface ApiRequestFileItem {
  key: string
  value: unknown
}

export interface ApiCaseParameterPayload {
  expected_update_time?: string
  release_id?: number | null
  is_test_point?: boolean | null
  id?: number
  protocol_expectation?: ApiProtocolExpectation
  case_detailed?: number | string
  api_info?: number | string
  error_retry?: number | null
  retry_interval?: number | null
  name?: string
  headers?: number[]
  is_case_headers?: number
  params?: string | null
  protocol_type?: string
  body_type?: string
  body_config?: JsonObject | null
  sse_config?: JsonObject | null
  front_sql?: ApiKeyValueItem[]
  front_func?: string | null
  ass_general?: ApiGeneralAssertionItem[]
  ass_sql?: ApiSqlAssertionItem[]
  ass_json_all?: JsonObject | JsonValue[] | null
  ass_text_all?: string | null
  ass_jsonpath?: ApiJsonPathAssertionItem[]
  ass_schema?: JsonObject | null
  posterior_sql?: ApiKeyValueItem[]
  posterior_response?: ApiKeyValueItem[]
  posterior_response_text?: ApiKeyValueItem[]
  posterior_sleep?: number | null
  posterior_file?: ApiKeyValueItem[] | null
  posterior_func?: string | null
  status?: number
  result_data?: ApiCaseStepResult | JsonObject | null
}

export interface ApiProtocolExpectation {
  mode?: string
  status_codes?: number[]
  inherit_system?: boolean
  checks?: string[]
}

export interface ApiCaseParameterQuery {
  id?: number | string
  case_detailed_id?: number | string
  page?: number
  pageSize?: number
  [key: string]: unknown
}

export interface ApiRequestResult {
  method?: string | null
  url?: string | null
  headers?: JsonObject | null
  params?: JsonObject | JsonValue[] | string | null
  protocol_type?: string | null
  body_type?: string | null
  body_config?: JsonObject | null
  sse_config?: JsonObject | null
  request_body?: unknown
  request_files?: ApiRequestFileItem[] | JsonObject | string | null
  posterior_file?: string | null
}

export interface ApiResponseResult {
  code: number
  time: number
  url?: string | null
  response_mode?: string | null
  request_protocol_type?: string | null
  request_body_type?: string | null
  request_headers?: JsonObject | null
  request_params?: JsonObject | JsonValue[] | string | null
  request_data?: unknown
  request_json?: JsonObject | JsonValue[] | null
  request_file?: ApiRequestFileItem[] | JsonObject | string | null
  request_body?: unknown
  request_content_type?: string | null
  headers: JsonObject
  json?: JsonObject | JsonValue[] | null
  text?: string | null
  sse_events?: JsonObject[] | null
  sse_stop_reason?: string | null
  error_msg?: string | null
}

export interface ApiAssertionResult {
  method: string
  expect?: unknown
  actual?: unknown
  ass_msg?: string | null
  group_name?: string | null
  group_logic?: string | null
  group_result?: boolean | null
  source_type?: string | null
  actual_source?: unknown
  expect_source?: unknown
  raw_config?: unknown
  resolved_config?: unknown
  status: number
}

export interface ApiCaseStepResult {
  id: number
  name: string
  status: number
  error_message?: string | null
  test_time?: string | null
  api_info_id: number
  ass?: ApiAssertionResult[] | null
  request: ApiRequestResult
  response?: ApiResponseResult | null
  cache_data: JsonObject
  data_factory_cache_data: JsonObject
}

export interface ApiAssertionVerifyPayload {
  id: number
  test_env: number
  assertions: Pick<ApiCaseParameterPayload, 'ass_text_all' | 'ass_jsonpath' | 'ass_general' | 'ass_sql'> & {
    ass_json_all?: object | null
    ass_schema?: object | null
  }
}

export interface ApiAssertionVerifyResult {
  parameter_id: number
  passed: boolean
  status: number
  error_message?: string | null
  result_count: number
  passed_count: number
  failed_count: number
  source_test_time?: string | null
  assertions: ApiAssertionResult[]
}
