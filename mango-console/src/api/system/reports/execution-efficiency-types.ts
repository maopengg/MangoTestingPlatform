import type { ReportIdentifier } from './test-suite-types'

interface EfficiencyOwnership {
  project_product: { id: number; name: string; project: { name: string } }
  module: { id: number; full_path: string } | null
}

interface EfficiencyLiveCase {
  id: ReportIdentifier
  test_suite_id: ReportIdentifier
  type: number
  case_id: ReportIdentifier
  case_name: string | null
  status: number
  create_time: string
  push_time: string | null
  retry: number
  wait_ms: number | null
  elapsed_ms: number | null
  stage: string
  stage_elapsed_ms: number | null
}

interface EfficiencyQueueRow extends EfficiencyOwnership {
  id: ReportIdentifier
  report_id: ReportIdentifier
  name: string
  create_time: string
  test_env: number
  project_product_id: number
  module_id: number | null
  api_concurrency_limit: number | null
  pending: number
  running: number
  completed: number
  effective_api_limit: number
  longest_wait_ms: number | null
  unknown_wait_count: number
  diagnosis: string
  current_case: EfficiencyLiveCase | null
}

interface EfficiencyAnomalyRow extends EfficiencyLiveCase, EfficiencyOwnership {
  report_id: ReportIdentifier
  report_name: string
  test_env: number
  module_id: number | null
  reason: string
}

export interface EfficiencyCurrent<Row = EfficiencyQueueRow | EfficiencyAnomalyRow> {
  items: Row[]
  count: number
  page: number
  page_size: number
  summary: {
    pending: number
    running: number
    report_count: number
    anomaly_count: number
    longest_wait_ms: number | null
  }
  workers: { online: number; capacity: number; running: number }
  as_of: string
  scope: string
}

export interface EfficiencyTiming {
  scope: { start_at: string; end_at: string; cohort: string }
  summary: {
    report_count: number
    completed: number
    sample_count: number
    covered_completed: number
    api_completed: number
    p50_ms: number | null
    p95_ms: number | null
    retry_count: number
    retry_duration_ms: number
    reports_without_details: number
  }
  basic: Array<{ type: number; name: string; total: number; completed: number; pending: number; running: number }>
  phases: Array<{ name: string; duration_ms: number }>
  trend: Array<{ time: string; completed: number; p50_ms: number | null; p95_ms: number | null }>
  slow_cases: Array<EfficiencyOwnership & {
    report_id: ReportIdentifier
    detail_id: ReportIdentifier
    case_id: ReportIdentifier
    case_name: string | null
    duration_ms: number
    started_at: string
    trace_id: string
    status: number
    dominant_phase: string
  }>
  slow_reports: Array<EfficiencyOwnership & {
    report_id: ReportIdentifier
    name: string
    running: boolean
    timing_complete: boolean
    observed_span_ms: number | null
    first_start_delay_ms: number | null
    timing_scope: string
  }>
  ranking_limit: number
}

export interface EfficiencyOptionsQuery {
  kind: 'tasks' | 'groups'
  product_id?: ReportIdentifier
  keyword: string
  page: number
  page_size: number
}

export interface EfficiencyOptions {
  items: Array<{ id: ReportIdentifier; name: string }>
  has_more: boolean
  page: number
  page_size: number
}
