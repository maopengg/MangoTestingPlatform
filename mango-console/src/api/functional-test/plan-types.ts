import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { UserReference, UserSavedRecord } from '@/api/user/profile-types'
import type { ManualCaseSaved } from './case-types'
import type { FunctionalIterationRecord } from './iteration-types'
import type { ManualSuiteRecord } from './suite-types'
import type { ManualCaseVersionSnapshot } from './types'

type PlanId = number | string

export interface FunctionalPlanQuery {
  id?: PlanId
  project_product?: PlanId | null
  name?: string
  scope_type?: number
  scope_type__in?: string
  status?: number
  status__in?: string
  owner?: PlanId
  requirement_version?: PlanId
  iteration?: PlanId
  page?: number
  pageSize?: number
}

export interface FunctionalPlanCreate {
  name: string
  project_product: PlanId
  owner: PlanId
  scope_type?: number
  requirement_version?: PlanId | null
  iteration?: PlanId | null
  scope_ref?: string | null
  environment?: string | null
  build_version?: string | null
  planned_start_time?: string | null
  planned_end_time?: string | null
  remark?: string | null
}

export type FunctionalPlanUpdate = Partial<FunctionalPlanCreate> & { id: PlanId }

export interface FunctionalPlanSaved extends Required<FunctionalPlanCreate> {
  id: number
  project_product: number
  owner: number
  requirement: number | null
  requirement_version: number | null
  iteration: number | null
  update_user: number | null
  status: number
  started_at: string | null
  finished_at: string | null
  create_time: string
  update_time: string
}

export interface FunctionalPlanRecord extends Omit<FunctionalPlanSaved,
  'project_product' | 'owner' | 'requirement_version' | 'iteration' | 'update_user'> {
  project_product: ProductCatalogRecord
  owner: UserSavedRecord
  requirement_version: ManualSuiteRecord | null
  iteration: FunctionalIterationRecord | null
  update_user: UserReference | null
  case_count: number
  execution_stats: Record<'total' | 'executed' | 'passed' | 'failed' | 'blocked' | 'skipped' | 'progress' | 'pass_rate', number>
  defect_count: number
  open_defect_count: number
  unlinked_failed_count: number
}

interface FunctionalPlanCaseSnapshot extends Pick<ManualCaseSaved,
  'case_no' | 'title' | 'category_level_1' | 'category_level_2' | 'category_level_3' |
  'priority' | 'test_types' | 'story_refs' | 'precondition' | 'test_point' |
  'test_steps' | 'expected_result' | 'acceptance_source' | 'automation_status' |
  'scenario_layer' | 'scenario_type' | 'scenario_tags' | 'test_data' | 'remark'> {
  project_product_id: number
  module_id: number
  owner_id: number
  automation_bindings: ManualCaseVersionSnapshot['automation_bindings']
}

export interface FunctionalPlanCaseRecord extends Partial<FunctionalPlanCaseSnapshot> {
  id: number
  plan: number
  case: number
  case_snapshot: Partial<FunctionalPlanCaseSnapshot>
  library_case_version: number
  sort: number
  result: number
  executor: UserReference | null
  execute_time: string | null
  actual_result: string | null
  execution_note: string | null
  create_time: string
  update_time: string
  project_product_path: string
  module_path: string
  owner_name: string
  executor_name: string
  defects: Array<{ id: number; defect_no: string; title: string; status: number }>
  open_defect_count: number
}

export interface FunctionalPlanDetail extends FunctionalPlanRecord {
  cases: FunctionalPlanCaseRecord[]
}

export interface FunctionalPlanRequirementOption {
  id: number
  requirement_id: number | null
  name: string
  version_no: number | null
  project_product_id: number
}

export interface FunctionalPlanRelatedQuery {
  iteration_id?: PlanId
  requirement_version_id?: PlanId
}

export interface FunctionalPlanCasesSelection {
  plan_id: PlanId
  plan_case_ids: PlanId[]
}

export interface FunctionalPlanCaseUpdate extends Partial<Omit<FunctionalPlanCaseSnapshot, 'automation_bindings'>> {
  id: PlanId
  sort?: number
  result?: number
  actual_result?: string | null
  execution_note?: string | null
}

export interface FunctionalPlanCasesAdded {
  created_count: number
  ignored_count: number
}

export interface FunctionalDefectRetestPlanCreate extends Pick<FunctionalPlanCreate,
  'environment' | 'build_version' | 'remark' | 'planned_start_time' | 'planned_end_time'> {
  id: PlanId
  name?: string
  owner?: PlanId
}
