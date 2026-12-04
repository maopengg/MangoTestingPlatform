export type PerformanceGoalTemplateKey = 'recommended' | 'custom'

export interface PerformanceGoalPayload {
  template_key: PerformanceGoalTemplateKey
  p95_ms: number
  max_error_rate: number
  min_load_achievement_rate: number
}

export type LoadType = 'concurrency' | 'arrival_rate' | 'iteration_rate'
export type LoadProfile = 'constant_concurrency' | 'fixed_iterations' | 'staircase' |
  'linear_ramp' | 'spike' | 'soak' | 'constant_arrival_rate' | 'constant_iteration_rate'

export interface LoadConfiguration {
  name: string
  profile: LoadProfile
  duration_seconds: number | null
  target_users: number | null
  target_rate: number | null
  rate_time_unit: 'second' | 'minute' | null
  preallocated_vus: number | null
  max_vus: number | null
  ramp_type: 'linear' | 'step'
  spawn_rate: number | null
  user_wait_min_ms: number | null
  user_wait_max_ms: number | null
  total_iterations: number | null
  start_users: number | null
  step_users: number | null
  step_interval_seconds: number | null
  ramp_seconds: number | null
  hold_seconds: number | null
  baseline_seconds: number | null
  recovery_seconds: number | null
}

export interface SourceCaseStep {
  key: string
  name: string
  api_info_id: number | null
  extractor_count: number
  check_count: number
}

export interface PerfSourceCaseRelease {
  value: number
  revision_id: number
  revision_checksum: string
  module_id: number
  case_flow: string
  step_count: number
  release_id: number
  case_id: number
  name: string
  label: string
  disabled: boolean
  compatible: boolean
  incompatible_reasons: string[]
  version_label: string
  revision_no: number
  module_full_path: string
  steps: SourceCaseStep[]
}

export interface PerfScenarioSaved {
  id: number
  project_product: number
  module: number
  name: string
  description: string | null
  engine: 'k6'
  owner: number | null
  tags: string[]
  execution_mode: string
  load_type: LoadType
  load_profile: string
  load_name: string
  duration_seconds: number
  total_iterations: number | null
  start_users: number | null
  step_users: number | null
  step_interval_seconds: number | null
  ramp_seconds: number | null
  hold_seconds: number | null
  baseline_seconds: number | null
  recovery_seconds: number | null
  target_users: number | null
  target_rate: string | null
  rate_time_unit: string | null
  preallocated_vus: number | null
  max_vus: number | null
  ramp_type: string
  spawn_rate: string | null
  goal_template_key: string
  goal_p95_ms: number
  goal_max_error_rate: string
  goal_min_load_achievement_rate: string
  default_executor_count: number
  node_failure_policy: string
  min_ready_nodes: number | null
  user_wait_min_ms: number
  user_wait_max_ms: number
  status: number
  version: number
  update_user: number | null
  create_time: string
  update_time: string
  source_api_case: number | null
  source_case_release: number | null
  source_case_revision: number | null
}

export interface PerfScenarioRecord extends Omit<PerfScenarioSaved, 'project_product' | 'module'> {
  project_product: { id: number; name: string }
  module: { id: number; name: string; full_path: string } | null
  module_full_path: string
  owner_name?: string | null
  step_count: number
}
export interface PerfScenarioDetail extends PerfScenarioSaved {
  module_full_path: string
  source_api_case_id: number | null
  source_case_release_id: number | null
  source_case_revision_id: number | null
  load_config: LoadConfiguration
  source_case: PerfSourceCaseRelease | null
  performance_goal: PerformanceGoalPayload
}
type NumericScenarioInput = 'target_rate' | 'spawn_rate' | 'goal_max_error_rate' | 'goal_min_load_achievement_rate'
export type PerfScenarioCreate = Pick<PerfScenarioSaved, 'name' | 'project_product' | 'module'> &
  Partial<Omit<PerfScenarioSaved, 'id' | 'version' | 'create_time' | 'update_time' | NumericScenarioInput>> &
  { [K in NumericScenarioInput]?: PerfScenarioSaved[K] | number }
export type PerfScenarioUpdate = Partial<PerfScenarioCreate> & { id: number }
export interface PerfScenarioQuery {
  page?: number
  pageSize?: number
  id?: number
  name?: string
  load_type?: LoadType
  load_type__in?: string
  status?: number
  project_product?: number
  module?: number
}
export interface PerfScenarioConfiguration {
  version: number
  source_case_release_id: number
  base: Pick<PerfScenarioCreate, 'name' | 'default_executor_count' | 'node_failure_policy' | 'min_ready_nodes' |
    'user_wait_min_ms' | 'user_wait_max_ms'>
  load_config: Partial<LoadConfiguration>
  performance_goal: PerformanceGoalPayload
}
export interface PerfScenarioExecutor {
  fingerprint: string
  executor_name: string
  capability_capacity: number
  last_seen_at: string
}
export interface PerfExecutorPreflightQuery {
  test_env: number
  selected_executor_fingerprints?: string[]
}
export interface PerfScenarioExecution extends Partial<PerfExecutorPreflightQuery> {
  remark?: string
  production_load_confirmed?: boolean
  capture_request?: boolean
  capture_response?: boolean
}
export interface PerfExecutorPreflight {
  can_run: boolean
  capacity_type: 'vu' | 'rps'
  required: number
  required_per_node: number
  requested_node_count: number
  online_candidate_count: number
  available_selected: number
  uncalibrated_selected_count: number
  selection_required: boolean
  selection_valid: boolean
  candidates: PerfExecutorCandidate[]
  selected: PerfExecutorCandidate[]
}
export interface PerfExecutorCandidate {
  fingerprint: string
  executor_name: string
  available: number
  calibrated: boolean
  last_seen_at: string
}
export interface PerfScriptPreview {
  scenario_version: number
  snapshot_hash: string
  script: string
  snapshot: string
}
