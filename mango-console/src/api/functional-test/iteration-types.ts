import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { UserReference, UserSavedRecord } from '@/api/user/profile-types'
import type { ManualSuiteRecord } from './suite-types'

export interface FunctionalIterationQuery {
  id?: number | string
  name?: string
  iteration_no?: string
  project_product?: number | string
  owner?: number | string
  owner__in?: string
  status?: number | string
  status__in?: string
  page?: number
  pageSize?: number
}

export interface FunctionalIterationCreate {
  iteration_no: string
  name: string
  project_product: number | string
  owner: number | string
  start_date: string
  end_date: string
  status?: number
  remark?: string | null
}

export type FunctionalIterationUpdate = Partial<FunctionalIterationCreate> & { id: number | string }

export interface FunctionalIterationSaved extends Required<FunctionalIterationCreate> {
  id: number
  project_product: number
  owner: number
  update_user: number | null
  create_time: string
  update_time: string
}

export interface FunctionalIterationRecord extends Omit<FunctionalIterationSaved, 'project_product' | 'owner' | 'update_user'> {
  project_product: ProductCatalogRecord
  owner: UserSavedRecord
  update_user: UserReference | null
  requirement_count: number
  plan_count: number
  open_defect_count: number
  test_metrics: { total: number; executed: number; progress: number; pass_rate: number }
}

export interface FunctionalIterationGanttQuery {
  iteration_id: number | string
  development_owner?: number | string
}

export interface FunctionalIterationGanttItem {
  id: string
  suite_id: number
  task_id: number | null
  item_kind: 'task' | 'requirement'
  requirement_id: number | null
  requirement_key: string
  requirement_name: string
  version_no: number
  priority: number
  status: number
  task_status: number | null
  planned_start_date: string | null
  planned_submit_date: string | null
  actual_submit_at: string | null
  time_progress: number
  overdue: boolean
  overlap: boolean
  overlap_with: string[]
}

export interface FunctionalIterationGantt {
  iteration: Pick<FunctionalIterationSaved, 'id' | 'iteration_no' | 'name' | 'start_date' | 'end_date' | 'status'>
  today: string
  groups: Array<{ owner_id: number | null; owner_name: string; items: FunctionalIterationGanttItem[] }>
  summary: { owner_count: number; requirement_count: number; overdue_count: number; overlap_count: number }
}

export interface FunctionalIterationBoard {
  iteration_id: number
  columns: Array<{ status: number; title: string; items: ManualSuiteRecord[] }>
  cancelled_count: number
}
