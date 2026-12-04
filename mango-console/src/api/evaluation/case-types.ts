import type { EvaluationDatasetWorkflow, EvaluationWorkflowScope, EvaluationWorkflowStage } from './dataset-types'
import type { EvaluationGrader, EvaluationGraderBinding, EvaluationInputVariable, EvaluationPageQuery } from './shared-types'

export interface EvaluationCaseQuery extends EvaluationPageQuery {
  name?: string
  status?: string
  status__in?: string
  target_type__in?: string
  project_product?: number
  project_product__in?: string
  module?: number
  module__in?: string
  test_env?: string | number
}

export interface EvaluationQualityGate {
  key: string
  metric_key?: string | null
  operator?: 'gte' | 'gt' | 'lte' | 'lt' | 'eq' | 'zero'
  threshold?: number
  severity?: 'critical' | 'warning'
  group_by?: string | null
}

export interface EvaluationCaseGrading {
  default_graders?: EvaluationGraderBinding[]
  required_graders?: EvaluationGraderBinding[]
  aggregation?: { policy_version?: 2; min_valid_rate?: number; min_effect_pass_rate?: number }
  quality_gates?: EvaluationQualityGate[]
}

export interface EvaluationCasePolicy {
  max_concurrency?: number
  item_timeout_seconds?: number
  retry_count?: number
  repeat_count?: number
  stop_on_critical_failure?: boolean
}

export interface EvaluationCaseConfig {
  schema_version?: 1
  ai?: { judge_profile_id?: string | null; summary_profile_id?: string | null; answer_profile_id?: string | null }
  data_selection?: { exclude?: boolean; item_ids?: number[] }
  target: {
    type: 'api_info' | 'script'
    ref_id?: number | null
    version_ref?: { kind: 'api_info_revision' | 'api_info_release'; id: number } | null
    parameters?: { code?: string }
  }
  mapping?: { output?: { paths?: string[] } }
  grading: EvaluationCaseGrading
  execution?: EvaluationCasePolicy
  answering?: { question_path?: string; max_tokens?: number } | null
  assessment?: { objective: string; scope?: string[]; exclusions?: string[]; score_interpretation: string } | null
}

export interface EvaluationStoredCaseConfig extends Required<Omit<EvaluationCaseConfig, 'assessment'>> {
  ai: Required<NonNullable<EvaluationCaseConfig['ai']>>
  data_selection: Required<NonNullable<EvaluationCaseConfig['data_selection']>>
  target: Required<EvaluationCaseConfig['target']>
  mapping: { output: { paths: string[] } }
  grading: {
    default_graders: EvaluationGrader[]
    required_graders: EvaluationGrader[]
    aggregation: Required<NonNullable<EvaluationCaseGrading['aggregation']>>
    quality_gates: Required<EvaluationQualityGate>[]
  }
  execution: Required<EvaluationCasePolicy>
  answering: Required<NonNullable<EvaluationCaseConfig['answering']>> | null
}

export interface EvaluationCaseCreate {
  name: string
  project_product: number
  description?: string | null
  module?: number | null
  dataset_version?: number | null
  owner?: number | null
  status?: string
  config?: EvaluationCaseConfig
}

export type EvaluationCaseUpdate = Partial<EvaluationCaseCreate> & { id: number }
export type EvaluationCaseStatusAck = { id: number; status: string }

interface EvaluationCaseRelations {
  id: number
  name: string
  description: string | null
  project_product: number
  project_product_data: { id: number; name: string }
  module: number | null
  module_data: { id: number; name: string; full_path: string } | null
  dataset_version: number | null
  dataset_name: string | null
  dataset_id: number | null
  dataset_version_no: number | null
  owner_name: string | null
  status: string
  update_time: string
}

export interface EvaluationCase extends EvaluationCaseRelations {
  owner: number | null
  update_user: number | null
  create_time: string
  config: EvaluationStoredCaseConfig | Record<string, never>
  dataset_input_variables: EvaluationInputVariable[]
  dataset_workflow_summary: (Required<Pick<EvaluationDatasetWorkflow, 'preparation' | 'sequence'>> & {
    steps: Array<{ name: string; stage: EvaluationWorkflowStage; scope: EvaluationWorkflowScope }>
  }) | null
}

export interface EvaluationCaseRow extends EvaluationCaseRelations {
  target_type?: EvaluationCaseConfig['target']['type']
  latest_result: {
    id: number
    status: string
    finished_at: string | null
    valid_rate: number | null
    average_score: number | null
    effect_pass_rate: number | null
  } | null
}

export interface EvaluationAiProfile {
  id: string
  name: string
  model: string
  enabled: boolean
  disabled_reason?: string
}

export interface EvaluationInterfaceQuery extends EvaluationPageQuery {
  module_id?: number
  selected_id?: number | null
  search?: string
}

export interface EvaluationInterfaceChoice {
  id: number
  name: string
  module_id: number | null
  protocol_type: string
  published: boolean
}

export interface EvaluationGradingPreview {
  items: Array<{ item_id: number; graders: Array<EvaluationGrader & { source: string }> }>
}
