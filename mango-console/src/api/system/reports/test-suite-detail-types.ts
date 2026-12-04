import type { JsonObject, JsonValue } from '@/types/apitest/case'
import type { ProductCatalogRecord } from '../projects/catalog-types'
import type { ReportIdentifier, TestSuiteSavedRecord } from './test-suite-types'

export interface TestSuiteDetailShareQuery {
  test_suite_id: ReportIdentifier
  type?: ReportIdentifier
  status?: ReportIdentifier
  is_excluded?: boolean | 'true' | 'false' | '1' | '0'
  case_keyword?: string
  page?: number
  pageSize?: number
}

export interface TestSuiteDetailQuery {
  id?: ReportIdentifier
  test_suite?: ReportIdentifier
  project_product?: number
  case_id?: ReportIdentifier
  type?: ReportIdentifier
  status?: ReportIdentifier
  is_excluded?: boolean
  page: number
  pageSize: number
}

export interface ReportDispositionRequest {
  is_excluded: boolean
  failure_reason: string
  failure_description: string
}

export interface TestSuiteDetailRecord extends ReportDispositionRequest {
  id: ReportIdentifier
  test_suite: TestSuiteSavedRecord
  type: number
  project_product: ProductCatalogRecord
  test_env: number
  case_id: ReportIdentifier
  case_name: string | null
  parametrize: JsonValue[]
  api_case_revision: ReportIdentifier | null
  api_case_release: ReportIdentifier | null
  config_checksum: string | null
  status: number
  error_message: string | null
  retry: number
  push_time: string | null
  case_sum: number
  success: number
  fail: number
  warning: number
  create_time: string
  update_time: string
  children: JsonValue
  has_result_data: boolean
  termination?: JsonObject
  execution_control?: JsonObject
}

export interface TestSuiteDetailResult extends TestSuiteDetailRecord {
  result_size: number
}

export interface TestSuiteResultOption {
  id: ReportIdentifier
  attempt_no: number
  is_latest: boolean
  is_case_latest: boolean
  result_size: number
  create_time: string | null
  update_time: string | null
  status_text: string | null
  label: string
  source_scope: string
  source_scope_name: string
  source_type: string
  source_type_name: string
  test_suite_id: ReportIdentifier | null
  test_suite_detail_id: ReportIdentifier | null
  trigger_user_name: string | null
}

export interface ReportExecutionCapacity {
  online_api_worker_count: number
  api_worker_thread_pool_size: number
  api_platform_limit: number
}

export interface ReportRetryAllQuery {
  test_suite_id: ReportIdentifier
  test_env?: number | null
  api_concurrency_limit?: number
  confirm_infrastructure_retry: boolean
}

export interface ReportRetryAllResult {
  test_env: number
  api_concurrency_limit: number | null
}

export type TestSuiteSummary = Record<
  'count' | 'excluded_count' | 'excluded_items' | 'raw_count' | 'raw_api_count' | 'raw_ui_count' |
  'raw_pytest_count' | 'raw_evaluation_count' | 'evaluation_count' | 'evaluation_in_progress_count' |
  'fail_count' | 'success_count' | 'warning_count' | 'stay_begin_count' | 'proceed_count' |
  'stopped_count' | 'blocked_count' | 'api_blocked_count' | 'ui_blocked_count' | 'pytest_blocked_count' |
  'api_count' | 'ui_count' | 'pytest_count' | 'api_in_progress_count' | 'ui_in_progress_count' |
  'pytest_in_progress_count', number>

export interface TestSuiteFailureReasons {
  items: Array<{ message: string; count: number; percent: number }>
  category_count: number
  failure_count: number
}

export interface ReportApiExportRequest {
  test_suite_id: ReportIdentifier
  status?: number | string | null
}

export interface ReportApiExportTask {
  task_id: string
  status: 'pending' | 'running' | 'success' | 'fail'
  progress: number
  message: string
  file_name: string | null
  file_path: string | null
  create_time: string
  finish_time: string | null
}

export interface ReportTraceQuery {
  result_id?: ReportIdentifier
  trace_id?: string
  test_suite_detail_id?: ReportIdentifier
  case_id?: ReportIdentifier
  include_list?: boolean
}

interface ReportTraceEntry {
  id: ReportIdentifier
  trace_id: string
  source_type: number
  test_suite_id: ReportIdentifier | null
  test_suite_detail_id: ReportIdentifier | null
  case_id: ReportIdentifier
  case_name: string | null
  user_id: number | null
  test_env: number | null
  status: number
  execution_phase: string | null
  worker_name: string | null
  started_at: string | null
  finished_at: string | null
  duration_ms: number | null
  error_message: string | null
  create_time: string | null
}

interface ReportTraceStep {
  id: ReportIdentifier
  parent_step_id: ReportIdentifier | null
  step_key: string
  step_type: string
  step_name: string
  status: number
  sort: number
  started_at: string | null
  finished_at: string | null
  duration_ms: number | null
  input_summary: JsonObject
  output_summary: JsonObject
  error_message: string | null
  detail_ref_type: string | null
  detail_ref_id: string | null
}

export interface ReportExecutionTrace extends ReportTraceEntry {
  summary: {
    execution_source?: string
    version_label?: string | null
    case_revision_no?: number | null
    [key: string]: unknown
  }
}

export type ReportExecutionTraceNode = Pick<ReportTraceStep,
  'step_type' | 'status' | 'duration_ms' | 'error_message' | 'detail_ref_type' | 'detail_ref_id'> & {
  id: string
  parent_step_id: string | null
  label: string
  summary: { input: JsonObject; output: JsonObject }
}

export interface ReportTraceResult {
  trace: ReportExecutionTrace | null
  trace_list?: ReportTraceEntry[]
  steps: ReportTraceStep[]
  nodes: ReportExecutionTraceNode[]
  edges: Array<{ source: string; target: string }>
}
