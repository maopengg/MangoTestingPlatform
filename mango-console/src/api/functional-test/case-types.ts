import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { ModuleSavedRecord } from '@/api/system/projects/module-types'
import type { UserReference, UserSavedRecord } from '@/api/user/profile-types'
import type { ManualSuiteRecord } from './suite-types'
import type { ManualCaseBinding } from './types'

type CaseId = number | string

export interface ManualCaseQuery {
  id?: CaseId
  suite?: CaseId
  suite__requirement_name?: string
  project_product?: CaseId
  module?: CaseId
  owner?: CaseId
  owner__in?: string
  case_no?: string
  title?: string
  category_level_1?: string
  category_level_2?: string
  category_level_3?: string
  priority?: CaseId
  priority__in?: string
  status?: CaseId
  status__in?: string
  test_type?: CaseId
  scenario_tag?: string
  automation_status?: string
  change_status?: CaseId
  automation_impact_status?: CaseId
  scenario_layer?: CaseId
  scenario_type?: CaseId
  include_descendants?: boolean
  sort_field?: string
  sort_order?: 'asc' | 'desc'
  page?: number
  pageSize?: number
}

export interface ManualCaseSaved {
  id: number
  suite: number | null
  project_product: number
  module: number
  case_no: string
  title: string
  category_level_1: string | null
  category_level_2: string | null
  category_level_3: string | null
  priority: number
  test_types: number[]
  story_refs: string[]
  precondition: string | null
  test_point: string
  test_steps: Array<{ action?: string; expected?: string }>
  expected_result: string | null
  acceptance_source: string | null
  status: number
  version_no: number
  owner: number
  update_user: number | null
  automation_status: string
  change_status: number
  automation_impact_status: number
  scenario_layer: number
  scenario_type: number
  scenario_tags: string[]
  test_data: string | null
  remark: string | null
  source_block_id: string | null
  source_text: string | null
  source_hash: string | null
  create_time: string
  update_time: string
}

export interface ManualCaseCreate extends Partial<Omit<ManualCaseSaved,
  'id' | 'suite' | 'project_product' | 'module' | 'owner' | 'update_user' |
  'version_no' | 'create_time' | 'update_time' | 'case_no' | 'title' | 'test_point' | 'test_types'>> {
  case_no: string
  title: string
  test_point: string
  test_types: number[]
  suite?: CaseId | null
  project_product?: CaseId | null
  module?: CaseId | null
  owner?: CaseId
}

export type ManualCaseUpdate = Partial<ManualCaseCreate> & {
  id: CaseId
  version_no?: number | string
  expected_version?: number | string
}

interface ManualCaseBindingRecord extends ManualCaseBinding {
  manual_case: number
  update_user: number | null
  relation_type: number
  optimize_reason: string | null
  automation_type_name: string
  relation_type_name: string
  optimize_status_name: string
  create_time: string
  update_time: string
}

export interface ManualCaseAutomationBind {
  case_id: CaseId
  automation_type: number
  automation_case_id: CaseId
  relation_type?: number
}

export interface ManualCaseAutomationBinding extends Omit<ManualCaseBindingRecord,
  'api_case' | 'ui_case' | 'update_user' | 'automation_type_name' | 'relation_type_name' | 'optimize_status_name'> {
  api_case: { id: CaseId; name: string } | null
  ui_case: { id: CaseId; name: string } | null
  update_user: UserReference | null
}

export interface ManualCaseRecord extends Omit<ManualCaseSaved,
  'suite' | 'project_product' | 'module' | 'owner' | 'update_user'
> {
  suite: ManualSuiteRecord | null
  project_product: ProductCatalogRecord
  module: ModuleSavedRecord
  owner: UserSavedRecord
  update_user: UserReference | null
  bindings: ManualCaseBindingRecord[]
}

type ManualCaseBulkFields = Pick<ManualCaseSaved,
  'case_no' | 'title' | 'category_level_1' | 'category_level_2' | 'category_level_3' |
  'priority' | 'test_types' | 'precondition' | 'test_point' | 'expected_result' |
  'acceptance_source' | 'test_data' | 'scenario_layer' | 'scenario_type' | 'scenario_tags' |
  'automation_status' | 'remark' | 'status'
> & { owner_id: CaseId; project_product_id: CaseId; module_id: CaseId }

// Grid changes carry the original cell values. The server validates each allowed column after merging with the saved row.
export type ManualCaseBulkValue = string | number | null | Array<string | number>
export type ManualCaseBulkChanges = Partial<Record<keyof ManualCaseBulkFields, ManualCaseBulkValue>>

export interface ManualCaseBatchUpdate {
  updates: Array<{ id: CaseId; version_no: number | string; changes: ManualCaseBulkChanges }>
}

type ManualCaseDraftCreate = Omit<ManualCaseBulkFields, 'owner_id' | 'project_product_id' | 'module_id'> & {
  draft_id?: string | null
  owner_id: CaseId | null
  project_product_id: CaseId | null
  module_id: CaseId | null
  story_refs?: ManualCaseSaved['story_refs']
  test_steps?: ManualCaseSaved['test_steps']
}

export interface ManualCaseBatchCreate {
  items: ManualCaseDraftCreate[]
}

export type ManualCaseDelete = number | CaseId[] | { ids: CaseId[] } | { id: CaseId | CaseId[] }

export interface FunctionalIterationCasesQuery {
  iteration_id: CaseId
  page?: number
  pageSize?: number
}

export interface FunctionalIterationCaseRecord extends ManualCaseRecord {
  iteration_plan_count: number
  iteration_open_defect_count: number
  iteration_recent_result: number
}

export interface ManualCaseCategoryQuery {
  project_product?: CaseId
  module?: CaseId
  category_level_1?: string
  category_level_2?: string
  keyword?: string
}

export type ManualCaseCategories = Record<'category_level_1' | 'category_level_2' | 'category_level_3', string[]>

interface ManualCaseModuleOption {
  key: number
  title: string
  case_count: number
}

export interface ManualCaseModuleDistribution {
  products: ManualCaseModuleOption[]
  modules: Array<ManualCaseModuleOption & { level: number | null; parent_id: number | null; path: string }>
}
