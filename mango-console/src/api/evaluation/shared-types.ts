export type EvaluationJsonObject = Record<string, unknown>
export type EvaluationJsonValue = string | number | boolean | null | EvaluationJsonObject | unknown[]

export interface EvaluationPageQuery {
  page?: number
  pageSize?: number
}

export interface EvaluationCollection<T> {
  items: T[]
  count: number
}

export interface EvaluationPage<T> extends EvaluationCollection<T> {
  page: number
  pageSize: number
}

export interface EvaluationInputVariable {
  name: string
  path: string
}

export interface EvaluationParameterSchema {
  type?: string
  title?: string
  default?: EvaluationJsonValue
  enum?: EvaluationJsonValue[]
  additionalProperties?: boolean | EvaluationParameterSchema
  description?: string
  minimum?: number
  maximum?: number
  properties?: Record<string, EvaluationParameterSchema>
  items?: EvaluationParameterSchema
  required?: string[]
  anyOf?: EvaluationParameterSchema[]
}

export interface EvaluationGraderBinding {
  grader_key: string
  grader_version?: number
  metric_key: string
  weight?: number
  threshold?: number
  hard_gate?: boolean
  enabled?: boolean
  parameters?: Record<string, unknown>
}

export type EvaluationGrader = Required<EvaluationGraderBinding>

export interface EvaluationGraderQuery {
  search?: string
  category__in?: string
}

export interface EvaluationGraderCatalogEntry {
  grader_key: string
  grader_version: number
  name: string
  category: 'model' | 'algorithm' | 'deterministic'
  description: string
  supported_tasks: string[]
  parameters_schema: EvaluationParameterSchema
  implementation_hash: string
  score_scale: { minimum: number; maximum: number }
  output: { score: string; passed: string; reason: string; evidence: string; confidence: string }
  examples: Array<{
    expected_output: EvaluationJsonValue
    actual_output: EvaluationJsonValue
    input_data?: EvaluationJsonValue
    expected_result: { note: string } | { score: number; passed: boolean }
    parameters: EvaluationJsonObject
    context?: EvaluationJsonValue
  }>
  uncertainty_rule: string
}
