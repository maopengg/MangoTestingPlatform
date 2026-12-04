import type { EvaluationJsonObject, EvaluationJsonValue } from './shared-types'
import type { EvaluationGrader, EvaluationGraderBinding, EvaluationInputVariable, EvaluationPageQuery, EvaluationParameterSchema } from './shared-types'

export interface EvaluationDatasetQuery extends EvaluationPageQuery {
  name?: string
  status?: string
  status__in?: string
  task_types?: string
}

export interface EvaluationDatasetCreate {
  name: string
  task_type: string[]
  description?: string | null
  owner?: number | null
  status?: string
}

export type EvaluationDatasetUpdate = Partial<EvaluationDatasetCreate> & { id: number }

export interface EvaluationDataset extends Required<EvaluationDatasetCreate> {
  id: number
  current_version: number
  update_user: number | null
  create_time: string
  update_time: string
}

export interface EvaluationDatasetRow extends EvaluationDataset {
  version_count: number
  item_count: number
}

export type EvaluationWorkflowAction = 'api_info' | 'script' | 'sql' | 'factory'
export type EvaluationWorkflowStage = 'prepare' | 'ready' | 'reference' | 'before_turn' | 'after_turn' | 'cleanup'
export type EvaluationWorkflowScope = 'execution' | 'group' | 'item'
export type EvaluationTurnKind = 'test' | 'material'

export interface EvaluationWorkflowBinding {
  resource: string
  project_product_id: number
  ref_id: number
  name?: string
  revision_id?: number | null
  content_hash?: string
  target_ref_id?: number | null
}

export interface EvaluationWorkflowStep {
  id: string
  name: string
  stage?: EvaluationWorkflowStage
  scope?: EvaluationWorkflowScope
  action?: EvaluationWorkflowAction
  resource?: string
  code?: string
  input_data?: EvaluationJsonValue
  paths?: string[]
  timeout_seconds?: number
  until_path?: string
  until_value?: EvaluationJsonValue
  failure_path?: string
  failure_value?: EvaluationJsonValue
  interval_seconds?: number
  turn_kind?: EvaluationTurnKind | null
  iterate_path?: string
}

export interface EvaluationDatasetWorkflow {
  preparation?: 'none' | 'read' | 'create'
  sequence?: 'independent' | 'conversation' | 'timeline'
  steps?: EvaluationWorkflowStep[]
  bindings?: EvaluationWorkflowBinding[]
}

export interface EvaluationDatasetSchema {
  schema_version?: 1
  hash_version?: 1
  input_schema?: EvaluationParameterSchema
  expected_schema?: EvaluationParameterSchema
  context_schema?: EvaluationParameterSchema
  metadata_schema?: EvaluationParameterSchema
  input_variables?: EvaluationInputVariable[]
  workflow?: EvaluationDatasetWorkflow
}

export interface EvaluationDatasetVersionUpdate {
  version_label?: string
  schema_snapshot?: EvaluationDatasetSchema
  change_summary?: string | null
}

export interface EvaluationDatasetVersionCreate extends EvaluationDatasetVersionUpdate {
  source_version_id?: number
}

export interface EvaluationDatasetVersion extends Required<EvaluationDatasetVersionUpdate> {
  id: number
  dataset: number
  version_no: number
  status: string
  content_hash: string
  item_count: number
  quality_report: Partial<EvaluationDatasetQuality>
  quality_warning_acknowledged_by: number | null
  quality_warning_acknowledged_at: string | null
  published_by: number | null
  published_at: string | null
  create_time: string
  update_time: string
}

export interface EvaluationDatasetQualityIssue {
  key: string
  message: string
  item_id?: number
  count?: number
  groups?: number[][]
  distribution?: Record<string, number>
}

export interface EvaluationDatasetQuality {
  valid: boolean
  item_count: number
  enabled_count: number
  missing_expected_count: number
  tag_distribution: Record<string, number>
  label_distribution: Record<string, number>
  errors: EvaluationDatasetQualityIssue[]
  warnings: EvaluationDatasetQualityIssue[]
  warning_acknowledged: boolean
}

export interface EvaluationDatasetItemsQuery extends EvaluationPageQuery {
  search?: string
}

export interface EvaluationWorkflowResourceQuery extends Pick<EvaluationPageQuery, 'page'> {
  action: EvaluationWorkflowAction
  project_product_id: number
  module_id?: number
  search?: string
}

export interface EvaluationWorkflowResource {
  id: number
  name: string
  available: boolean
}

export interface EvaluationDatasetInputPreview {
  input_variables: EvaluationInputVariable[]
  input_data: EvaluationJsonValue
}

export interface EvaluationDatasetItemGrading {
  schema_version?: 1
  mode?: 'inherit' | 'replace'
  graders?: EvaluationGraderBinding[]
}

export interface EvaluationDatasetScenarioTurn {
  kind?: EvaluationTurnKind
  name?: string
  input_data?: EvaluationJsonValue
  expected_output?: EvaluationJsonObject
  context?: EvaluationJsonObject
  score?: boolean
}

export interface EvaluationDatasetItemScenario {
  group_key?: string
  order?: number
  turns?: EvaluationDatasetScenarioTurn[]
}

export interface EvaluationDatasetItemSource {
  kind?: 'manual' | 'api_info' | 'factory' | 'sql'
  binding?: EvaluationWorkflowBinding | null
  module_id?: number | null
  query?: string
  key?: string
  parameters?: EvaluationJsonObject
  variables?: EvaluationInputVariable[]
  timeout_seconds?: number
}

export interface EvaluationDatasetItemCreate {
  input_data?: EvaluationJsonValue
  expected_output?: EvaluationJsonObject
  context?: EvaluationJsonObject
  metadata?: EvaluationJsonObject
  tags?: string[]
  priority?: 'P0' | 'P1' | 'P2' | 'P3'
  weight?: number | string
  enabled?: boolean
  grading_config?: EvaluationDatasetItemGrading
  scenario?: EvaluationDatasetItemScenario
  data_source?: EvaluationDatasetItemSource
}

export type EvaluationDatasetItemUpdate = EvaluationDatasetItemCreate & { id: number }

export interface EvaluationDatasetItem extends Required<Omit<EvaluationDatasetItemCreate, 'weight' | 'grading_config'>> {
  id: number
  weight: string
  grading_config: Omit<EvaluationDatasetItemGrading, 'graders'> & { graders?: EvaluationGrader[] }
  dataset_version: number
  content_hash: string
  create_time: string
  update_time: string
}

export interface EvaluationApiCaseAudit {
  items: Array<{
    case_id: number
    case_name: string
    project_product_id?: number
    module_id?: number | null
    variant_count?: number
    ground_truth_count?: number
    output_extractor_count?: number
    structured_assertion_count?: number
    ready: boolean
    issues: string[]
    recommendation: string
  }>
}

export interface EvaluationApiCaseImport {
  imported: Array<{ id: number; created: boolean }>
  skipped: Array<{ case_id: number; index: number; reason: string }>
  imported_count: number
  skipped_count: number
}
