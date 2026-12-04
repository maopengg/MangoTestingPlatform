import type { EvaluationJsonObject, EvaluationJsonValue } from '@/api/evaluation/shared-types'
import type { EvaluationDatasetItemCreate, EvaluationDatasetItemGrading, EvaluationDatasetItemSource, EvaluationDatasetSchema, EvaluationDatasetWorkflow, EvaluationTurnKind } from '@/api/evaluation/dataset-types'
import type { GraderBinding, InputVariable } from '../types'

export interface EvaluationDatasetRecord {
  id: number
  name: string
  task_type: string[] | string | null
  status: string
  description?: string | null
  current_version?: number | null
  version_count?: number
  item_count?: number
  update_time?: string | null
}

export interface EvaluationDatasetRow extends Omit<EvaluationDatasetRecord, 'task_type'> {
  task_type: string[]
}

export interface DatasetFilters {
  name: string
  task_type: string[]
  status: string[]
}

export interface DatasetForm {
  id: number | null
  name: string
  description: string
  task_type: string[]
  status: string
}

export type DatasetWorkflow = EvaluationDatasetWorkflow

export type DatasetSchemaSnapshot = EvaluationDatasetSchema

export interface DatasetVersion {
  id: number
  status: string
  version_no?: number
  version_label?: string
  item_count?: number
  published_at?: string | null
  schema_snapshot?: DatasetSchemaSnapshot
}

export interface DatasetConfiguration extends DatasetSchemaSnapshot {
  input_variables: InputVariable[]
  workflow: DatasetWorkflow
}

export interface DatasetScenarioTurn {
  kind?: EvaluationTurnKind
  name?: string
  input_data?: EvaluationJsonValue
  expected_output?: EvaluationJsonObject
  context?: EvaluationJsonObject
  score?: boolean
}

export interface DatasetItemScenario {
  group_key?: string
  order?: number
  turns?: DatasetScenarioTurn[]
}

export interface DatasetSourceBinding {
  resource: string
  project_product_id?: number
  ref_id?: number
  name?: string
  revision_id?: number | null
  content_hash?: string
  target_ref_id?: number | null
}

export interface DatasetItemSource {
  kind?: EvaluationDatasetItemSource['kind']
  binding?: DatasetSourceBinding | null
  module_id?: number | null
  query?: string
  key?: string
  parameters?: EvaluationJsonObject
  variables?: InputVariable[]
  timeout_seconds?: number
}

export interface DatasetItemGrading {
  schema_version?: 1
  mode?: NonNullable<EvaluationDatasetItemGrading['mode']>
  graders?: GraderBinding[]
}

export interface DatasetItem {
  id: number
  input_data: EvaluationJsonValue
  expected_output: EvaluationJsonObject
  context?: unknown
  tags?: string[]
  priority?: EvaluationDatasetItemCreate['priority']
  weight?: number | string
  enabled: boolean
  grading_config?: DatasetItemGrading
  scenario?: DatasetItemScenario
  data_source?: DatasetItemSource
}

export interface DatasetItemForm {
  id: number | undefined
  version_id: number | null
  input_text: string
  expected_text: string
  context_text: string
  tags_text: string
  priority: NonNullable<EvaluationDatasetItemCreate['priority']>
  weight: number | undefined
  enabled: boolean
  grading_config: DatasetItemGrading
  scenario: DatasetItemScenario
  data_source: DatasetItemSource
}

export interface DatasetQualityIssue {
  key: string
  message: string
  item_id?: number
  count?: number
  groups?: number[][]
}

export interface DatasetQualityReport {
  item_count?: number
  enabled_count?: number
  missing_expected_count?: number
  errors?: DatasetQualityIssue[]
  warnings?: DatasetQualityIssue[]
  warning_acknowledged?: boolean
}
