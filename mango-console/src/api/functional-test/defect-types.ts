import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { ModuleListRecord } from '@/api/system/projects/module-types'
import type { UserReference, UserSavedRecord } from '@/api/user/profile-types'

type DefectId = number | string

export interface FunctionalDefectScope {
  project_product?: DefectId
  module?: DefectId
}

export interface FunctionalDefectQuery extends FunctionalDefectScope {
  keyword?: string
  title?: string
  source_type?: DefectId
  defect_type?: DefectId
  severity?: DefectId
  priority?: DefectId
  status?: DefectId
  reporter?: DefectId
  assignee?: DefectId
  requirement_version?: DefectId
  source_plan?: DefectId
  create_time_start?: string
  create_time_end?: string
  update_time_start?: string
  update_time_end?: string
  page?: number
  pageSize?: number
}

export interface FunctionalDefectRelatedQuery {
  plan_id?: DefectId | null
  iteration_id?: DefectId | null
  requirement_version_id?: DefectId | null
}

interface FunctionalDefectStep {
  sort?: number
  action: string
  expected?: string
  actual?: string
}

export interface FunctionalDefectCreate {
  title: string
  project_product: DefectId
  actual_result: string
  module?: DefectId | null
  requirement_version?: DefectId | null
  assignee?: DefectId | null
  source_type?: number
  defect_type?: number
  severity?: number
  priority?: number
  resolution?: number | null
  resolution_note?: string | null
  description?: string | null
  precondition?: string | null
  reproduce_steps?: FunctionalDefectStep[]
  expected_result?: string | null
  environment?: string | null
  attachment_file_ids?: DefectId[]
  case_ids?: DefectId[]
  plan_case_ids?: DefectId[]
}

export type FunctionalDefectUpdate = Partial<FunctionalDefectCreate> & { id: DefectId }

interface FunctionalDefectRelation {
  id: number
  defect: number
  case: number | null
  plan_case: number | null
  case_no: string
  case_title: string
  plan_id?: number
  plan_name?: string
  snapshot?: Record<string, unknown>
  result?: number
  executor_name?: string
  execute_time?: string | null
  create_time: string
}

export interface FunctionalDefectRecord extends Omit<Required<FunctionalDefectCreate>,
  'project_product' | 'module' | 'assignee' | 'case_ids' | 'plan_case_ids'
> {
  id: number
  defect_no: string
  project_product: ProductCatalogRecord
  module: ModuleListRecord | null
  reporter: UserSavedRecord
  assignee: UserReference | null
  update_user: UserReference | null
  status: number
  resolved_at: string | null
  closed_at: string | null
  create_time: string
  update_time: string
  relations: FunctionalDefectRelation[]
  relation_count: number
}

export interface FunctionalDefectTransition {
  id: DefectId
  status: DefectId
  assignee?: DefectId | null
  resolution?: DefectId | null
  resolution_note?: string | null
}

export interface FunctionalDefectStats {
  open_count: number
  my_pending_count: number
  serious_count: number
  resolved_pending_count: number
}

export interface FunctionalDefectRelationUpdate {
  id: DefectId
  case_ids?: DefectId[]
  plan_case_ids?: DefectId[]
}
