import type { ReportIdentifier } from './test-suite-types'

type Rate = number | null
type Period = { start: string; end: string }
type QualityCounts = Record<
  'suite_count' | 'detail_count' | 'success_count' | 'failed_count' | 'warning_count' |
  'proceed_count' | 'stay_begin_count' | 'stopped_count' | 'blocked_count' | 'unfinished_count', number>
type Feedback = {
  p95_first_feedback_seconds: number | null
  p95_feedback_seconds: number | null
  feedback_sample_count: number
  feedback_report_count: number
  feedback_sample_coverage: Rate
}
type Cards = QualityCounts & Feedback & {
  final_pass_rate: Rate
  completion_rate: Rate
  flaky_rate: Rate
  flaky_count: number
  issue_count: number
  data_completeness: Rate
}
type Dimension = Pick<QualityCounts, 'detail_count' | 'success_count' | 'failed_count' | 'warning_count'> & { final_pass_rate: Rate }
type Environment = { environment: number; environment_name: string }
type ReportTimes = {
  latest_suite_id: ReportIdentifier | null
  latest_status: number | null
  latest_time: string | null
  last_success_time: string | null
}
type TaskIdentity = Environment & {
  task_id: ReportIdentifier
  task_name: string
  timing_strategy_name: string
  project_product_name: string
  module_name: string
  execution_scope: string
  execution_scope_name: string
}
type ModuleQuality = Dimension & {
  module_key: string
  module_id: ReportIdentifier | null
  module_path: string
  project_name: string
  project_product_name: string
  completed_count: number
  suite_count: number
  case_count: number
  execution_scope_name: string
  latest_failed_suite_id: ReportIdentifier | null
  latest_issue_suite_id: ReportIdentifier | null
  latest_failed_time: string | null
  latest_issue_time: string | null
  previous_final_pass_rate: Rate
  pass_rate_delta: Rate
  quality_level: 'danger' | 'warning' | 'success'
  quality_label: string
}

export interface EffectivenessOverviewResponse {
  period: Period
  previous_period: Period
  two_periods_ago_period: Period
  three_periods_ago_period: Period
  cards: Cards
  comparison: {
    has_previous: boolean
    final_pass_rate_delta: Rate
    flaky_rate_delta: Rate
    detail_count_delta: number | null
    issue_count_delta: number | null
    issue_rate_delta: Rate
    previous_cards: Cards
  }
  period_quality: Array<Period & QualityCounts & { key: string; label: string; final_pass_rate: Rate; completion_rate: Rate }>
  benefits: Feedback & Record<
    'report_count' | 'execution_count' | 'unique_case_count' | 'detected_issue_count' | 'abnormal_result_count' |
    'affected_case_count' | 'retry_recovered_count' | 'period_recovered_case_count' | 'active_day_count' |
    'project_product_count' | 'module_count' | 'environment_count', number> & {
    scene_benefits: Array<Record<'suite_count' | 'execution_count' | 'unique_case_count' | 'success_count' | 'abnormal_count' | 'active_day_count', number> & { scene: string; name: string }>
    automation_types: Array<{ type: number; name: string; count: number }>
  }
  insights: Array<{ level: string; title: string; description: string }>
  trend: Array<{ date: string; date_value: string; detail_count: number; failed_count: number; warning_count: number; final_pass_rate: Rate }>
  status_distribution: Array<{ status: number; name: string; value: number }>
  scene_distribution: Array<Dimension & { scene: string; scene_name: string }>
  scope_distribution: Array<Dimension & { scope: string; scope_name: string }>
  environment_quality: Array<Environment & Omit<QualityCounts, 'success_count' | 'proceed_count' | 'stay_begin_count' | 'stopped_count' | 'blocked_count'> & {
    final_pass_rate: Rate; completion_rate: Rate; max_case_duration_seconds: number | null
  }>
  scene_matrix: {
    scenes: Array<{ value: string; label: string }>
    environments: Array<{ value: number; label: string }>
    values: Record<string, Record<string, { detail_count: number; final_pass_rate: Rate; failed_count: number }>>
  }
  automation_type_quality: Array<{
    type: number; type_name: string; execution_count: number; unique_case_count: number; success_count: number
    failed_count: number; warning_count: number; unfinished_count: number; final_pass_rate: Rate; retry_recovered_count: number
  }>
  task_source_summary: { task_count: number; report_count: number; execution_count: number; report_success_count: number }
  task_health: Array<TaskIdentity & ReportTimes & {
    diagnostic_file_path: string | null; execution_scenes: string[]; execution_scene_names: string[]
    suite_count: number; report_completed_count: number; report_success_count: number; report_success_rate: Rate
    execution_count: number; issue_count: number; final_pass_rate: Rate; consecutive_abnormal: number
  }>
  failed_case_ranking: Array<Environment & {
    task_id: ReportIdentifier | null; task_name: string; case_type: number; case_type_name: string; case_id: ReportIdentifier
    case_name: string; project_product_name: string; attempt_count: number; failed_count: number; failure_rate: Rate
    latest_failed_detail_id: ReportIdentifier; latest_failed_suite_id: ReportIdentifier; latest_error: string; latest_time: string
  }>
  module_quality: ModuleQuality[]
  module_risks: ModuleQuality[]
  convergence: {
    direction: string; current_issue_count: number; previous_issue_count: number; issue_count_delta: number
    current_issue_rate: Rate; previous_issue_rate: Rate; issue_rate_delta: Rate
    affected_case_count: number; new_issue_case_count: number; recovered_case_count: number
  }
  inspection_tasks: Array<TaskIdentity & ReportTimes & {
    consecutive_failures: number; detail_count: number; failed_count: number; final_pass_rate: Rate
  }>
}

type AiItem = { title: string; detail: string }
type AiMetadata = { model: string; generated_at: string }
export interface EffectivenessAiSummary {
  headline: string
  executive_summary: string
  quality_trend: { status: 'improving' | 'stable' | 'declining' | 'unknown'; label: string; analysis: string }
  benefits: Array<AiItem & { evidence: string }>
  risks: Array<AiItem & { severity: string }>
  recommendations: Array<AiItem & { priority: string; target_type: 'module' | 'environment' | 'task' | 'status' | 'all'; target_value: string }>
  chart_insights: Record<string, string>
  component_insights: Record<string, string>
}

export type EffectivenessAiResponse =
  | { available: false; reason: string; setup_path: string }
  | (AiMetadata & { available: true; summary: EffectivenessAiSummary })
  | (AiMetadata & { available: boolean; insights: Record<string, string> })
