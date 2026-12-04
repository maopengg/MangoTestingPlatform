import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { ModuleSavedRecord } from '@/api/system/projects/module-types'
import type { UserReference } from '@/api/user/profile-types'
import type { UiCaseFrontCustomItem, UiCaseFrontSqlItem, UiCasePosteriorSqlItem } from '@/types/uitest/case'
import type { UiAuthCacheConfig } from './auth-config-types'
import type { UiCasePageStepExecution } from './execution-types'

type CaseId = number | string

export type UiCasePublicationStatus = 'unpublished' | 'prepublished' | 'published'

export interface UiCaseQuery {
  page?: number
  pageSize?: number
  id?: CaseId
  name?: string
  project_product?: CaseId
  module?: CaseId
  module__in?: string
  level__in?: string
  scenario_layer__in?: string
  scenario_type__in?: string
  scenario_tags?: string[]
  case_people__in?: string
  status__in?: string
  update_user__in?: string
  publication_status?: UiCasePublicationStatus
}

export interface UiCaseParameterSet {
  name: string
  parametrize: UiCaseFrontCustomItem[]
}

export interface UiCaseCreate {
  project_product: CaseId
  module: CaseId
  name: string
  case_people: CaseId
  level?: number
  status?: number
  case_flow?: string | null
  scenario_layer?: number
  scenario_type?: number
  scenario_tags?: string[]
  scenario_description?: string | null
  parametrize?: UiCaseParameterSet[]
  front_custom?: UiCaseFrontCustomItem[]
  front_sql?: UiCaseFrontSqlItem[]
  front_public?: CaseId[]
  front_auth_config?: CaseId[]
  posterior_sql?: UiCasePosteriorSqlItem[]
}

export type UiCaseUpdate = Partial<UiCaseCreate> & { id: CaseId }

export interface UiCaseSaved extends Required<UiCaseCreate> {
  id: number
  project_product: number
  module: number
  case_people: number
  front_public: number[]
  front_auth_config: number[]
  update_user: number | null
  publication_status: UiCasePublicationStatus
  create_time: string
  update_time: string
}

export interface UiCaseRecord extends Omit<UiCaseSaved, 'project_product' | 'module' | 'case_people' | 'update_user'> {
  project_product: ProductCatalogRecord
  module: ModuleSavedRecord
  case_people: UserReference
  update_user: UserReference | null
  is_product_owner: boolean
}

export interface UiCaseBatchResult {
  case_ids: number[]
  test_env: number
  test_suite_id: number
}

export interface UiCaseExecution {
  execution_id: string | null
  slot_id: string | null
  executor_connection_id: string | null
  send_user: string
  test_suite_details: number | null
  test_suite_id: number | null
  id: number
  name: string
  project_product: number
  project_product_name: string
  module_name: string
  test_env: number
  case_people: string
  front_custom: UiCaseFrontCustomItem[]
  front_sql: UiCaseFrontSqlItem[]
  posterior_sql: UiCasePosteriorSqlItem[]
  parametrize: unknown[]
  data_factory_cache_data: Record<string, unknown>
  data_factory_execution_ids: number[]
  data_factory_auto_cleanup_execution_ids: number[]
  ui_auth_cache: UiAuthCacheConfig | null
  steps: UiCasePageStepExecution[]
  task_id?: number | string
  task_status?: string
}
