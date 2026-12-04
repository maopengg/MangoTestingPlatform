import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { ModuleSavedRecord } from '@/api/system/projects/module-types'
import type { UserReference } from '@/api/user/profile-types'
import type { FlowData, UINode } from '@/types/components'
import type { UiStepConditionGroup, UiStepHealingPolicy } from '@/types/uitest/case'
import type { UiPageId, UiPageSaved } from './page'

export interface UiPageStepQuery {
  page?: number
  pageSize?: number
  id?: UiPageId
  name?: string | number
  project_product?: UiPageId
  module?: UiPageId
  page_id__in?: string | number
  status__in?: string | number
  update_user__in?: string | number
}

export type UiPageStepFlow = Omit<FlowData, 'nodes'> & {
  nodes: Array<Omit<UINode, 'config'> & { config?: object }>
}

export interface UiPageStepCreate {
  project_product: UiPageId
  module: UiPageId
  page: UiPageId
  name: string
  flow_data?: UiPageStepFlow | Record<string, never>
  goal?: string | null
  entry_criteria?: UiStepConditionGroup | Record<string, never>
  success_criteria?: UiStepConditionGroup | Record<string, never>
  healing_enabled?: boolean
  healing_policy?: UiStepHealingPolicy | Record<string, never>
  status?: number
}

export type UiPageStepUpdate = Partial<UiPageStepCreate> & { id: UiPageId; parent_id?: UiPageId }

export interface UiPageStepSaved extends Required<UiPageStepCreate> {
  id: number
  project_product: number
  module: number
  page: number
  create_time: string
  update_time: string
  update_user: number | null
  run_flow: string | null
  config_version: number
}

export interface UiPageStepRecord extends Omit<UiPageStepSaved, 'project_product' | 'page' | 'module' | 'update_user'> {
  project_product: ProductCatalogRecord
  page: UiPageSaved
  module: ModuleSavedRecord
  update_user: UserReference | null
}

export interface UiPageStepAssetProject {
  id: number
  value: string
  label: string
  node_type: 'project'
  children: Array<{
    id: number
    value: number
    label: string
    node_type: 'project_product'
    project_id: number
    project_name: string
    full_title: string
  }>
}

export interface UiPageStepAssetModule {
  value: number
  label: string
  name: string
  level: number | null
  parent_id: number | null
  project_product_id: number
}

export interface UiPageStepAssetOption {
  value: number
  label: string
  step_id: number
  step_name: string
  page_id: number
  page_name: string
  page_url: string
  module_id: number
  module_name: string
  module_path: string
  project_product_id: number
  project_product_name: string
  project_id: number
  project_name: string
  product_path: string
}

export interface UiPageStepReferenceCase {
  id: number
  name: string
  status: number
  update_time: string
  case_people: UserReference
  project_product: {
    id: number
    name: string
    project: { id: number; name: string }
  }
  module: Pick<ModuleSavedRecord, 'id' | 'name' | 'superior_module_1' | 'superior_module_2'>
}

export interface UiPageStepRecordingResult {
  page_step_id: number
  name: string
  detail_count: number
  detail_ids: number[]
  element_ids: number[]
  flow_data: UiPageStepFlow
  run_flow: string | null
}

export interface UiPageStepHealRecord {
  id: number
  page_step_id: number
  executor_task_id: number | null
  trace_id: string
  dispatch_id: string | null
  test_env: number | null
  source_version: number
  failed_node_id: string | null
  trigger: string
  status: string
  writeback_status: string
  confidence: number
  user_message: string
  error_message: string | null
  action_types: string[]
  reviewed_by_id: number | null
  reviewed_at: string | null
  create_time: string
  update_time: string
}

export interface UiPageStepHealPage {
  items: UiPageStepHealRecord[]
  count: number
  page: number
  page_size: number
}

export interface UiPageStepHealDetail extends UiPageStepHealRecord {
  before_state: Record<string, unknown>
  after_state: Record<string, unknown>
  proposed_plan: Record<string, unknown>
  executed_plan: Record<string, unknown>
}

export interface UiPageStepVersion {
  id: number
  version: number
  source: string
  source_heal_record_id: number | null
  created_by_id: number | null
  create_time: string
}

export interface UiPageStepRollbackResult {
  page_step_id: number
  config_version: number
  version_id: number
}
