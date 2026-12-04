import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { ModuleListRecord } from '@/api/system/projects/module-types'
import type { UserReference, UserSavedRecord } from '@/api/user/profile-types'
import type { FunctionalIterationRecord } from './iteration-types'

type SuiteId = number | string

export interface ManualSuiteQuery {
  id?: SuiteId
  project_product?: SuiteId
  module?: SuiteId
  include_descendants?: boolean
  requirement?: SuiteId
  iteration_ref?: SuiteId
  requirement_name?: string | number
  requirement_name__in?: string
  sync_status?: number | string
  sync_status__in?: string
  update_user?: SuiteId
  update_user__in?: string
  page?: number
  pageSize?: number
}

export interface FunctionalRequirementSaved {
  id: number
  name: string
  requirement_key: string
  project_product: number
  owner: number
  update_user: number | null
  status: number
  issue_type: number
  requirement_category: number
  create_time: string
  update_time: string
}

export interface ManualSuiteSaved {
  id: number
  requirement: number | null
  version_no: number | null
  previous_version: number | null
  project_product: number
  module: number | null
  iteration: string | null
  iteration_ref: number | null
  delivery_team: number | null
  sort_order: number
  priority: number
  development_owner: number | null
  planned_start_date: string | null
  planned_submit_date: string | null
  actual_submit_at: string | null
  requirement_name: string | null
  description: string | null
  test_required: boolean
  automation_recommended: boolean
  effect_test_required: boolean
  planned_release_date: string | null
  customer_deadline_date: string | null
  committed_release_date: string | null
  actual_release_at: string | null
  customer_ref: string | null
  owner: number
  update_user: number | null
  last_sync_time: string | null
  sync_status: number
  case_count: number
  automated_case_count: number
  automation_coverage_percent: string
  need_optimize_count: number
  status: number
  create_time: string
  update_time: string
}

type SuiteIdField = 'project_product' | 'module' | 'owner' | 'iteration_ref'
type ManualSuiteFields = Partial<Omit<ManualSuiteSaved,
  SuiteIdField | 'id' | 'create_time' | 'update_time' | 'last_sync_time' | 'update_user'
>> & Partial<Record<SuiteIdField, SuiteId>>

export type ManualSuiteCreate = ManualSuiteFields & Record<SuiteIdField, SuiteId>
export type ManualSuiteUpdate = ManualSuiteFields & { id: SuiteId }

export interface ManualSuiteRecord extends Omit<ManualSuiteSaved,
  'requirement' | 'project_product' | 'module' | 'owner' | 'update_user' |
  'development_owner' | 'iteration_ref' | 'delivery_team'
> {
  requirement: FunctionalRequirementSaved | null
  project_product: ProductCatalogRecord
  module: ModuleListRecord | null
  owner: UserSavedRecord
  update_user: UserReference | null
  development_owner: UserReference | null
  iteration_ref: FunctionalIterationRecord | null
  delivery_team: {
    id: number
    name: string
    status: number
    description: string | null
    update_user: number | null
    update_user_info: UserReference | null
    create_time: string
    update_time: string
  } | null
  test_metrics: FunctionalIterationRecord['test_metrics']
  task_metrics: {
    total: number
    completed: number
    progress: number
    estimated_person_days: number
    actual_person_days: number
  }
  open_defect_count: number
}

export interface ManualSuiteDeleteResult {
  deleted_suite_ids: number[]
  deleted_count: number
  retained_case_count: number
  deleted_resource_count: number
}

export interface ManualSuiteTransition {
  id: SuiteId
  status: number | string
  expected_update_time?: string
}

export interface ManualSuiteTransitionResult {
  suite: ManualSuiteRecord
  warnings: string[]
}

export interface FunctionalModuleCount {
  module_id: number
  direct_count: number
  total_count: number
}

interface ManualSuiteContextCandidate {
  suite_id: number
  requirement_id: number | null
  requirement_name: string | null
  version_no: number | null
  iteration: string | null
  module_id: number | null
  module_name: string | null
  module_level: number | null
  module_path: string
  owner_name: string | null
  update_time: string
  case_count: number
  relation: 'requirement_version' | 'module_requirement'
  resource_count: number
  resource_counts: Record<string, number>
  resources: Array<{
    id: number
    title: string
    context_key: number
    content_type: number
    parse_status: number
    enabled: boolean
    update_time: string
    selectable: boolean
  }>
}

export interface ManualSuiteContextCandidates {
  current_suite_id: number
  requirement_versions: ManualSuiteContextCandidate[]
  module_requirements: ManualSuiteContextCandidate[]
}
