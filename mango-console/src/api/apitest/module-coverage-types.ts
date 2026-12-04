import type { JsonObject, JsonValue } from '@/types/apitest/case'

export interface CoverageScopeQuery {
  project_product?: number
  module?: number
  module__in?: string
  repository_key?: string
  branch?: string
}
export interface CoverageQuery extends CoverageScopeQuery {
  page?: number
  pageSize?: number
  keyword?: string
  progress?: string
  inventory_progress?: string
  analysis_progress?: string
  coverage_progress?: string
  automation_progress?: string
  name?: string
  interface_name?: string
  status?: string
  include_removed?: boolean
  analysis_status__in?: string
  resolution_status?: string
  resolution_status__in?: string
  coverage_status__in?: string
  sync_action__in?: string
  method__in?: string
  api_info_binding_status?: string
  coverage_policy?: string
  coverage_reason?: string
  api_info_id?: number
  change_status?: string
  execution_result?: string
  coverage_validity?: string
  scenario_tag?: string
  scenario_layer?: number
  scenario_type?: number
}

interface CoverageModuleSummary { id: number; name: string; full_path: string }
interface CoverageProductSummary { id: number; name: string; project: { id: number; name: string } | null }

export interface CoverageScanRecord {
  id: number
  project_product: CoverageProductSummary
  module: CoverageModuleSummary | null
  include_descendants: boolean
  repository_key: string
  repository_name: string
  branch: string
  commit_sha: string
  base_commit_sha: string | null
  test_env: number | null
  scan_mode: string
  scope_type: string
  target_interface: number | null
  expected_case_count: number
  expected_interface_count: number
  idempotency_key: string
  status: string
  summary: JsonObject
  skill_name: string
  skill_version: string
  schema_version: number
  created_by: number | null
  create_time: string
  update_time: string
  started_at: string | null
  finished_at: string | null
}
export interface CoverageScanUploadStatus {
  count: number
  expected_count: number
  interface_count: number
  expected_interface_count: number
  items: Array<{ source_key: string; submitted_hash: string; sync_action: string }>
  interface_items: CoverageScanUploadStatus['items']
  complete: boolean
  page: number
  page_size: number
}
interface CoverageResolutionCounts {
  resolved_interface_count: number
  placeholder_interface_count: number
  gap_interface_count: number
  unresolved_interface_sample_limit?: number
  unresolved_interfaces?: Array<{ status: string; source_key: string; reason: string; next_action?: string; resumption_point?: string }>
}
export interface CoverageScanValidation extends CoverageResolutionCounts {
  valid: boolean
  inventory_only: boolean
  valid_with_gaps: boolean
  expected_case_count: number
  received_case_count: number
  expected_interface_count: number
  received_interface_count: number
  invalid_case_snapshot_count: number
  target_mismatch_count: number
  blocking_errors: string[]
  gap_errors: string[]
  errors: string[]
}

interface CoverageSnapshotBase {
  id: number
  scan: number
  commit_sha: string
  content_hash: string
  submitted_hash: string
  sync_action: string
  create_time: string
}
export interface CoverageCaseSnapshot extends CoverageSnapshotBase {
  coverage_case: number
  interface_snapshot: number | null
  api_case: number | null
  api_case_revision: number | null
  payload: JsonObject
  message: string | null
}
export interface CoverageInterfaceSnapshot extends CoverageSnapshotBase {
  interface_name: string
  method: string
  url: string
  project_product: number
  module: number | null
  module_interface: number | null
  api_info: number | null
  api_info_binding_status: string
  api_info_binding_reason: string
  repository_key: string
  branch: string
  source_key: string
  source_key_hash: string
  mermaid: string
  node_ids: string[]
  branch_ids: string[]
  gap_reason: string
  next_action: string
  resumption_point: string
  resolution_status: string
  resolution_reason: string
  lifecycle_status: string
  is_current: boolean
  removed_at: string | null
}
export interface CoverageSnapshotDiff<T> {
  current: T | null
  previous: T | null
  diff: { changed: boolean; changed_fields: string[]; changes: Array<{ field: string; previous: JsonValue; current: JsonValue }> }
}
interface CoverageCaseResult {
  id: number
  name: string
  status: string
  test_ownership: string
  scenario_layer: number
  scenario_type: number
  scenario_tags: string[]
  api_case: number | null
  api_case_name: string | null
  execution_result: string
  coverage_validity: string
  coverage_validity_reason: string
}
export interface CoverageCaseRecord extends CoverageCaseResult {
  project_product: CoverageProductSummary
  module: CoverageModuleSummary
  repository_key: string
  branch: string
  source_key: string
  source_key_hash: string
  interface_source_key: string
  interface_source_key_hash: string
  api_case_revision: number | null
  first_seen_scan: number
  last_seen_scan: number
  last_reviewed_scan: number | null
  current_snapshot: number
  module_interface: number | null
  interface_name?: string
  method?: string
  url?: string
  current_commit: string
  payload: JsonObject
  change_status: string
  create_time: string
  update_time: string
  removed_at: string | null
}
export interface CoverageCaseFlow {
  interface_source_key: string
  mermaid: string
  node_ids: string[]
  branch_ids: string[]
  selected_node_ids: string[]
  selected_branch_ids: string[]
  flow_scan_id: number | null
  coverage_interface_id: number | null
  coverage_validity: string
  coverage_validity_reason: string
}
interface CoverageInterfaceStatus {
  id: number
  module: CoverageModuleSummary | null
  owner_module: CoverageModuleSummary | null
  module_interface_id: number | null
  is_cross_module_reuse: boolean
  repository_key: string
  branch: string
  interface_name: string
  method: string
  url: string
  case_count: number
  target_case_count: number
  completed_case_count: number
  coverage_rate: number
  coverage_policy: string
  coverage_reason: string
  coverage_status: string
  resolution_status: string
  resolution_reason: string
  analysis_status: string
  gap_reason: string
  next_action: string
  resumption_point: string
  lifecycle_status: string
  latest_scan_id: number | null
  first_scan_id: number | null
  latest_commit_sha: string | null
  api_info_id: number | null
  api_info_binding_status: string
  api_info_binding_reason: string
}
export interface CoverageInterfaceRecord extends CoverageInterfaceStatus {
  key: string
  project_product: CoverageProductSummary
  interface_source_key: string
  interface_source_key_hash: string
  effective_completed_case_count: number
  deferred_case_count: number
  api_case_count: number
  valid_case_count: number
  effective_valid_case_count: number
  pending_review_case_count: number
  effective_pending_review_case_count: number
  invalid_case_count: number
  effective_invalid_case_count: number
  removed_at: string | null
  sync_action: string
  update_time: string
}
export interface CoverageInterfaceDetail extends CoverageInterfaceStatus {
  source_key: string
  source_key_hash: string
  project_product_id: number
  module_id: number | null
  current_snapshot_id: number
  flow_scan_id: number
  mermaid: string
  node_ids: string[]
  branch_ids: string[]
  cases: Array<CoverageCaseResult & {
    test_scenario: string | null
    core_assertion: string | null
    legacy_scenario_assertion: string | null
    remark: string | null
    node_ids: string[]
    branch_ids: string[]
  }>
  case_page: number
  case_page_size: number
}

export interface CoverageMetrics extends CoverageResolutionCounts {
  case_total: number
  excluded_interface_count: number
  target_case_count: number
  pending_case_count: number
  deferred_case_count: number
  valid_case_count: number
  effective_valid_case_count: number
  pending_review_case_count: number
  effective_pending_review_case_count: number
  invalid_case_count: number
  effective_invalid_case_count: number
  completed_case_count: number
  api_case_completion_rate: number
  effective_completed_case_count: number
  effective_coverage_rate: number
  executed_case_count: number
  passed_case_count: number
  failed_case_count: number
  partial_case_count: number
  execution_pass_rate: number
  effective_executed_case_count: number
  effective_passed_case_count: number
  effective_execution_pass_rate: number
  api_total: number
  interface_usage_total: number
  bound_api_info_count: number
  unbound_api_info_count: number
  ambiguous_api_info_count: number
  mismatch_api_info_count: number
  api_info_binding_rate: number
  entered_api_total: number
  api_entry_rate: number
  ownership: Record<string, number>
  latest_scan_id: number | null
  latest_commit_sha: string | null
}
