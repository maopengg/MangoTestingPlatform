import type { LoadConfiguration, LoadType, PerformanceGoalTemplateKey, PerfSourceCaseRelease, PerfExecutorCandidate, PerfExecutorPreflight } from '../../../../api/perf/scenario-types'

export interface PerformanceGoal {
  p95_ms: number
  error_rate_percent: number
  load_achievement_rate_percent: number
}

export interface LoadConfigurationChange {
  loadType: LoadType
  configuration: LoadConfiguration
}

// Arco 数值框清空返回 undefined，API 中未适用字段使用 null。
export type LoadConfigurationDraft = {
  [Key in keyof LoadConfiguration]: Exclude<LoadConfiguration[Key], null> |
    (null extends LoadConfiguration[Key] ? undefined : never)
}

export interface ScenarioExecutionDraft {
  test_env: number | undefined
  selected_executor_fingerprints: string[]
  remark: string
  production_load_confirmed: boolean
  capture_request: boolean
  capture_response: boolean
}

export type ExecutorCandidate = Omit<PerfExecutorCandidate, 'last_seen_at'>
export type ExecutorPreflight = Pick<PerfExecutorPreflight, 'can_run' | 'capacity_type' |
  'required_per_node' | 'requested_node_count'> & {
  candidates: ExecutorCandidate[]
  selected: ExecutorCandidate[]
}

export type ScriptPreviewTab = 'script' | 'snapshot'

export interface ScenarioForm {
  name: string
  engine: 'k6'
  project_product: number | null
  version: number | null
  source_case_release_id: number | undefined
  default_executor_count: number | undefined
  node_failure_policy: 'strict' | 'continue'
  min_ready_nodes: number | undefined
  load_type: LoadType
}

export type SourceCaseRelease = Pick<PerfSourceCaseRelease, 'release_id' | 'case_id' | 'name' | 'label' | 'disabled' | 'compatible' | 'incompatible_reasons' | 'version_label' | 'revision_no' | 'module_full_path' | 'steps'>

export interface ScenarioConfigurationRecord {
  id: number
  form: ScenarioForm
  load: LoadConfiguration
  source: SourceCaseRelease | null
  goal: PerformanceGoal
  goalTemplate: PerformanceGoalTemplateKey
}

export type PerformanceGoalDraft = { [Key in keyof PerformanceGoal]: number | undefined }
