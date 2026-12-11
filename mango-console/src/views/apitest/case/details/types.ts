import type { ApiCallbackRule, ApiCallbackCheck } from '@/api/apitest/callback-types'
import type { ApiCaseParameterPayload } from '@/types/apitest/case-parameter'
export type ConfigSearchTarget = {
  stepId?: string | number
  scenarioId?: string | number
  caseApiType?: string
  caseApiSonType?: string
  detailType?: string
  detailTab?: string
}

export type ConfigSearchDocument = ConfigSearchTarget & {
  location: string
  fieldLabel: string
  value: unknown
}

export type ConfigSearchMatch = ConfigSearchTarget & {
  location: string
  path: string
  preview: string
}

export type CaseEntityId = string | number
export type ScenarioEditorMode = 'create' | 'edit' | 'copy'
export interface CaseWorkspaceRecord {
  id: CaseEntityId
  name: string
  project_product: { id: CaseEntityId } | null
  front_custom: import('@/types/apitest/case').ApiKeyValueItem[]
  front_sql: import('@/types/apitest/case').ApiKeyValueItem[]
  front_headers: number[]
  front_public: number[]
  front_auth_config: number[]
  callback_checks: CallbackRuleDraft[]
  posterior_sql: import('@/types/apitest/case').ApiKeyValueItem[]
  parametrize?: import('@/types/apitest/case').ApiParametrizeSuite[]
  published_release_id?: number | null
  draft_version_id?: number | null
  publication_status?: string
  scenario_description?: string | null
  update_time?: string | null
}
export interface ApiCaseStep {
  id: CaseEntityId
  name?: string
  case?: number | { id: number }
  case_sort?: number | null
  logical_id?: string
  api_info_release?: number | null
  api_info: {
    id: CaseEntityId
    project_product?: CaseEntityId | { id: CaseEntityId } | null
    module?: CaseEntityId | { id: CaseEntityId } | null
    name?: string
    method?: number | string | null
    url?: string
    protocol_type?: string
    body_type?: string
  }
  execution_config?: { is_recovery?: boolean }
  runtime_result_outdated?: boolean
  status?: number
  error_message?: string | null
  api_info_snapshot_source_missing?: boolean
}
export interface ApiCaseScenario
  extends Omit<
    ApiCaseParameterPayload,
    | 'id'
    | 'body_config'
    | 'ass_json_all'
    | 'ass_schema'
    | 'sse_config'
    | 'result_data'
    | 'front_sql'
    | 'posterior_sql'
    | 'posterior_response'
    | 'posterior_response_text'
    | 'posterior_sleep'
    | 'posterior_file'
    | 'ass_jsonpath'
    | 'ass_general'
    | 'ass_sql'
  > {
  id: number
  test_time?: string | null
  allow_failure?: boolean
  is_test_point?: boolean | null
  __formatted?: boolean
  __persistedHeaders?: number[]
  runtime_result_outdated?: boolean
  body_config?: {
    protocol_expectation?: import('@/types/apitest/case-parameter').ApiProtocolExpectation
    [key: string]: unknown
  } | null
  ass_json_all?: unknown
  ass_schema?: unknown
  sse_config?: Record<string, unknown> | null
  front_sql: import('@/types/apitest/case').ApiKeyValueItem[]
  posterior_sql: import('@/types/apitest/case').ApiKeyValueItem[]
  posterior_response: import('@/types/apitest/case').ApiKeyValueItem[]
  posterior_response_text: import('@/types/apitest/case').ApiKeyValueItem[]
  posterior_sleep?: number | string | null
  posterior_file?: object | null
  ass_jsonpath: import('@/types/apitest/case-parameter').ApiJsonPathAssertionItem[]
  ass_general: Array<
    Omit<import('@/types/apitest/case-parameter').ApiGeneralAssertionItem, 'value'> & {
      value: Partial<import('@/types/apitest/case-parameter').ApiGeneralAssertionValue>
    }
  >
  ass_sql: Array<
    Omit<import('@/types/apitest/case-parameter').ApiSqlAssertionItem, 'datasource_alias'> & {
      datasource_alias: number | null
    }
  >
  result_data?: {
    id?: number
    status?: number
    test_time?: string | null
    error_message?: string | null
    automatic_retry_condition?: boolean
    response?: { code: number; json?: unknown; text?: string | null; [key: string]: unknown } | null
    [key: string]: unknown
  } | null
  __assertion_verify_result?: import('@/types/apitest/case-parameter').ApiAssertionResult[] | null
  __assertion_verify_signature?: string | null
  __assertion_verify_stale?: boolean
  __assertion_compare_open?: boolean
}
export interface CaseGlobalOption {
  value: number
  name: string
  disabled: boolean
  envText: string
  statusText: string
  type?: number
  typeText?: string
  key?: string
  authType?: number
  authTypeText?: string
  testEnv?: number | string | null
  isCommonEnv?: boolean
}
export interface CaseAssertionMethod {
  value: string
  label: string
  children?: CaseAssertionMethod[]
  parameter?: import('@/types/apitest/case-parameter').ApiGeneralAssertionParameter[]
}
export interface CaseResourceOptions {
  ass: CaseAssertionMethod[]
  textAss: CaseAssertionMethod[]
  caseHeadersList: number[]
  headers_list: Array<{ id: number; name?: string; key: string; value: string }>
  parameter_headers_list: Array<{ id: number; name?: string; key: string; value: string }>
  datasourceAliasOptions: Array<{ label: string; value: number; dbType: string }>
  publicOptions: CaseGlobalOption[]
  authConfigOptions: CaseGlobalOption[]
}

export interface ScenarioPatch {
  id: number
  changes: Record<string, unknown>
}

export type CallbackRuleDraft = Omit<ApiCallbackRule, 'mock_config_id'> & { mock_config_id?: number }
export type CallbackCheckDraft = ApiCallbackCheck

// Execution result data (from getApiCaseExecutionResultDetail)
export interface ExecutionResultStep {
  id: string | number
  logical_id?: string | null
  api_info?: { id: string | number; name?: string } | null
  status?: number
  error_message?: string | null
  test_time?: string | null
  result_data?: Record<string, unknown> | null
  execution_config?: { is_recovery?: boolean } | null
  runtime_result_outdated?: boolean
  [key: string]: unknown
}

export interface ExecutionResultData {
  test_time?: string | null
  trace_id?: string
  steps?: ExecutionResultStep[]
  [key: string]: unknown
}

// Configuration summary item
export interface ApiCaseConfigurationSummaryItem {
  id: number
  name?: string
  project_product?: { id: number } | null
  module?: { id: number } | null
  [key: string]: unknown
}

// Bound / related task item
export interface ApiCaseTaskItem {
  id: number
  name?: string
  project_product?: { id: number } | null
  [key: string]: unknown
}

// Assertion method option (tree node)
export interface AssertionMethodOption {
  value: string
  label: string
  children?: AssertionMethodOption[]
}

// Datasource alias option
export interface DatasourceAliasOption {
  label: string
  value: number
  dbType: string
}

// Header reference item
export interface HeaderReferenceItem {
  id: number
  name?: string
  key: string
  value: string
  [key: string]: unknown
}

// Scenario data factory count
export interface ScenarioDataFactoryCount {
  scenario_id: number
  count: number
}

// Latest execution result summary (for tab badge)
export interface LatestExecutionResultSummary {
  id: number
  status: number
  test_time?: string | null
  error_message?: string | null
  result_data?: Record<string, unknown> | null
  [key: string]: unknown
}
