import type {
  ApiCaseVersionListRow,
  ApiCaseBatchRunRequestItem,
} from '@/types/apitest/case-version'
import type { ApiParametrizeSuite } from '@/types/apitest/case'
export type CaseEntityId = string | number
export interface CaseListRow extends ApiCaseVersionListRow {
  module?: { id: number; name?: string; full_path?: string } | null
  case_people?: { id: number; name?: string } | null
  level?: number | null
  scenario_layer?: number | null
  scenario_type?: number | null
  scenario_tags?: string[]
  scenario_description?: string | null
  parametrize?: CaseParametrizeSuite[]
}
export interface CaseMetadataDraft {
  project_product: CaseEntityId | CaseEntityId[] | null
  module: CaseEntityId | null
  name: string
  level: number | null
  scenario_layer: number
  scenario_type: number
  scenario_tags: string[]
  scenario_description: string
  case_people: number | null
}
export interface CaseParametrizeSuite extends Omit<ApiParametrizeSuite, 'parametrize'> {
  parametrize: Array<{ key: string; value: string | null; test_envs?: number[] }>
}
export interface UserOption {
  value: number | string
  label: string
}
export type RelatedTask = import('@/api/apitest/case-types').ApiCaseRelatedTask
export type TaskBindingItem = ApiCaseBatchRunRequestItem
