import type { EvaluationJsonObject, EvaluationJsonValue } from './shared-types'
import type { EvaluationCaseConfig, EvaluationCaseGrading, EvaluationCasePolicy } from './case-types'
import type { EvaluationDatasetItemCreate, EvaluationDatasetSchema, EvaluationWorkflowScope, EvaluationWorkflowStage } from './dataset-types'
import type { EvaluationGrader, EvaluationPageQuery } from './shared-types'

export interface EvaluationExecutionCreate {
  test_env: number
  trigger_type?: 'manual' | 'api'
  item_ids?: number[] | null
  idempotency_key?: string | null
}

export interface EvaluationExecutionAck {
  id: number
  execution_no: string
  status: string
}

export interface EvaluationExecutionQuery extends EvaluationPageQuery {
  test_env?: number | string
  test_env__in?: string
  status?: string
  status__in?: string
  started_after?: string
  started_before?: string
}

export interface EvaluationItemResultsQuery extends EvaluationPageQuery {
  execution_status__in?: string
  grade_status__in?: string
  verdict__in?: string
  error_category__in?: string
}

export interface EvaluationExecutionSummary {
  total?: number
  item_count?: number
  valid?: number
  invalid?: number
  passed?: number
  failed?: number
  warning?: number
  valid_rate?: number | null
  effect_pass_rate?: number | null
  average_score?: number | null
  memory_qa?: { counts: Record<string, number>; rates: Record<string, number> }
  ai_summary?: {
    status: string
    overview?: string
    findings?: string[]
    recommendations?: string[]
    error_message?: string
  }
}

export interface EvaluationWorkflowRecord {
  step_id: string
  name: string
  stage: EvaluationWorkflowStage
  scope: EvaluationWorkflowScope
  item_id: number | null
  status: string
  output: EvaluationJsonValue
  error_message: string | null
  duration_ms: number | null
}

interface EvaluationExecutionSnapshot {
  schema_version: 1
  hash_version: 1
  case: { id: number; name: string }
  dataset: { id: number; version_id: number; version_no: number; content_hash: string }
  selection: { item_ids: number[]; items_hash: string; scope: 'subset' | 'full' | 'retry_subset' }
  target: EvaluationJsonObject
  mapping: NonNullable<EvaluationCaseConfig['mapping']>
  grader_bindings: Record<string, EvaluationGrader>
  grader_implementations: Record<string, string>
  grading: EvaluationCaseGrading
  execution: EvaluationCasePolicy
  environment: EvaluationJsonObject
  request: EvaluationJsonObject
  signatures: EvaluationJsonObject
  input_variable: string
  dataset_config: EvaluationDatasetSchema
  assessment: EvaluationCaseConfig['assessment']
  answering: EvaluationCaseConfig['answering']
  answer_model: EvaluationJsonObject | null
  summary_model: EvaluationJsonObject | null
}

interface EvaluationExecutionData extends EvaluationExecutionAck {
  case: number
  dataset_version: number
  test_env: number
  verdict: string
  progress: number
  summary: EvaluationExecutionSummary
  create_time: string
  started_at: string | null
  finished_at: string | null
  retry_of: number | null
  created_by_name?: string
}

export interface EvaluationExecutionRow extends EvaluationExecutionData {
  case_name?: string
}

export interface EvaluationCaseExecution extends EvaluationExecutionData {
  trigger_type: 'manual' | 'api' | 'retry'
  report_detail: number | null
  idempotency_key: string | null
  snapshot: EvaluationExecutionSnapshot
  details: {
    schema_version?: 1
    error_category?: string | null
    error_message?: string | null
    diagnostic_ref?: EvaluationJsonObject
    workflow?: EvaluationWorkflowRecord[]
    cleanup_errors?: string[]
  }
  stop_requested: boolean
  lease_owner: string | null
  lease_expires_at: string | null
  created_by: number | null
  update_time: string
}

interface EvaluationItemDetails {
  schema_version?: 1
  references?: {
    oracle: EvaluationJsonObject
    fixture: EvaluationJsonObject
    raw_output: EvaluationJsonObject
    execution: EvaluationJsonObject
    runtime: Array<{ key: string; target_id: number; content_hash: string; output: EvaluationJsonObject; record_count: number }>
  }
  timing?: { execution_ms: number | null; grade_ms: number | null }
  error_message?: string | null
  cleanup_error?: string | null
  workflow?: EvaluationWorkflowRecord[]
  turns?: Array<{
    index: number
    name: string
    input: EvaluationJsonValue
    expected: EvaluationJsonObject
    output: EvaluationJsonValue
    scored: boolean
    score: number | null
    verdict: string
  }>
}

export interface EvaluationItemResultRow {
  id: number
  execution: number
  dataset_item_id: number
  repeat_index: number
  execution_status: string
  grade_status: string
  verdict: string
  score: string | null
  details: EvaluationItemDetails
  error_category: string | null
}

export interface EvaluationItemResult extends EvaluationItemResultRow {
  dataset_item: number
  item_snapshot: Partial<Omit<EvaluationDatasetItemCreate, 'weight'>> & {
    id?: number
    weight?: string
    dependency_only?: boolean
    content_hash?: string
    effective_graders?: Array<{ binding_hash: string; source: string }>
  }
  actual_output: EvaluationJsonValue
  resolved_expected_output: EvaluationJsonObject
  attempts: Array<{
    attempt_no: number
    status: string
    create_time: string
    update_time: string
    duration_ms: number | null
    output_snapshot: EvaluationJsonValue
    execution_ref: EvaluationJsonObject
    error_category: string | null
    error_message: string | null
  }>
  grades: Array<{
    id: number
    item_result: number
    grader_key: string
    grader_version: number
    score: string | null
    raw_value: EvaluationJsonValue
    passed: boolean
    grading_snapshot: Partial<{ schema_version: 1; binding_hash: string; metric: string; threshold: number | null; weight: number; turn_index: number }>
    hard_gate: boolean
    evidence: EvaluationJsonObject
    reason: string | null
    confidence: string | null
    create_time: string
  }>
  create_time: string
  update_time: string
}
