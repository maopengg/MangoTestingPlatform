import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { ModuleListRecord } from '@/api/system/projects/module-types'
import type { UserReference, UserSavedRecord } from '@/api/user/profile-types'
import type { ApiKeyValueItem, ApiParametrizeSuite, JsonObject, JsonValue } from '@/types/apitest/case'
import type { ApiCaseParameterPayload } from '@/types/apitest/case-parameter'
import type { ApiCasePublicationReadModel, ApiCasePublicationStatus, ApiCaseVersionListRow } from '@/types/apitest/case-version'
import type { ApiCallbackRule } from './callback-types'
import type { ApiInfoSaved } from './info-types'

type Id = number | string

export interface ApiCaseDraftWrite {
  expected_update_time: string
  release_id?: number | null
}

export interface ApiCaseDraftWriteResult {
  expected_update_time: string
  release_id: number
}

export interface ApiCasePayload {
  id?: number
  expected_update_time?: string
  release_id?: number | null
  project_product?: Id
  module?: Id
  name?: string
  case_flow?: string | null
  case_people?: number
  parametrize?: ApiParametrizeSuite[]
  level?: number
  scenario_layer?: number
  scenario_type?: number
  scenario_tags?: string[]
  scenario_description?: string | null
  front_custom?: ApiKeyValueItem[]
  front_sql?: ApiKeyValueItem[]
  front_headers?: number[]
  front_public?: number[]
  front_auth_config?: number[]
  callback_checks?: Array<Omit<ApiCallbackRule, 'mock_config_id'> & { mock_config_id?: number }>
  posterior_sql?: ApiKeyValueItem[]
  status?: number
}

export interface ApiCaseCreate extends ApiCasePayload {
  project_product: Id
  module: Id
  name: string
  case_people: number
}

export interface ApiCaseQuery {
  id?: Id
  id__in?: string
  page?: number
  pageSize?: number
  project_product?: Id
  project_product_id?: Id
  module?: Id
  module__in?: string
  name?: string
  status?: Id
  status__in?: string
  level?: Id
  level__in?: string
  scenario_layer?: Id
  scenario_layer__in?: string
  scenario_type?: Id
  scenario_type__in?: string
  scenario_tags?: string[]
  case_people?: Id
  case_people__in?: string
  update_user?: Id
  update_user__in?: string
  create_time__gte?: string
  create_time__lt?: string
  result_scope?: 'displayed_version'
  scheduled_task?: 'bound' | 'unbound'
  execution_configuration__in?: string
  execution_configuration?: string
  publication_status?: ApiCasePublicationStatus
  publication_status__in?: string
}

export interface ApiCaseDetailedPayload {
  expected_update_time?: string
  release_id?: number | null
  api_info_release?: Id | null
  execution_config?: { is_recovery?: boolean; case_headers_empty?: boolean; empty_header_scenario_ids?: number[] }
  id?: Id
  case?: number | string
  api_info?: number | string
  case_sort?: number
  status?: number
  error_message?: string | null
  parent_id?: number | string
}

export interface ApiCaseDataFactoryPayload {
  id?: number
  case?: number | string
  template?: number | string
  name?: string
  stage?: number
  sort?: number
  field_overrides?: JsonObject
  cleanup_strategy?: number | null
  status?: number
  source_id?: Id
  source_type?: number
}

export interface ApiCaseIdentity extends Required<Omit<ApiCasePayload, 'front_custom' | 'front_sql' |
  'front_headers' | 'front_public' | 'front_auth_config' | 'posterior_sql' | 'callback_checks'>> {
  project_product: number
  module: number
  update_user: number | null
  resource_cleanup: JsonObject[]
  callback_checks: ApiCallbackRule[]
  front_custom: NonNullable<ApiCasePayload['front_custom']>
  front_sql: NonNullable<ApiCasePayload['front_sql']>
  front_headers: number[]
  front_public: number[]
  front_auth_config: number[]
  posterior_sql: NonNullable<ApiCasePayload['posterior_sql']>
}

export interface ApiCaseSaved extends Omit<ApiCaseIdentity, 'project_product' | 'module' | 'case_people' | 'update_user'> {
  project_product: ProductCatalogRecord
  module: ModuleListRecord
  case_people: UserSavedRecord
  update_user: UserReference | null
}

export interface ApiCaseRecord extends ApiCaseSaved, ApiCasePublicationReadModel {
  create_time: string
  update_time: string
  update_time_display: string
  has_product_owner: boolean
  list_result?: ApiCaseVersionListRow['list_result']
}

export interface ApiCaseBoundTask {
  task_detail_id: number
  task_id: number
  task_name: string
  timing_strategies: Array<{ id: number; name: string; cron: string }>
  test_envs: number[]
  case_people_name: string
  status: number
  is_notice: number
  fail_notice: number
  update_time: string
  project_product_id: number
  module_id: number | null
}

export interface ApiCaseRelatedTask extends Omit<ApiCaseBoundTask, 'task_detail_id'> {
  task_detail_id: number | null
  relation_key: string
  relation_type: 'manual' | 'automatic'
  execution_scope: number
  matching_test_envs: number[]
  case_types: number[]
  execution_scenes: string[]
  module_name: string | null
}

export type ApiCaseExecutionVersion = 'editing' | 'prepublished' | 'published'
export interface ApiCaseBatchResult {
  case_ids: number[]
  test_suite_id: Id
  test_env: number
  execution_name: string
  api_concurrency_limit: number | null
  execution_version: ApiCaseExecutionVersion
  executions: Array<{
    case_id: number
    case_release_id: number | null
    version_no: number | null
    execution_source: ApiCaseExecutionVersion
  }>
}
export interface ApiCaseExecutionCapacity {
  online_api_worker_count: number
  api_worker_thread_pool_size: number
  api_platform_limit: number
}

export interface ApiCaseStepSaved extends Required<Omit<ApiCaseDetailedPayload,
  'id' | 'parent_id' | 'case_sort' | 'case' | 'api_info' | 'api_info_release' | 'expected_update_time' | 'release_id'>> {
  id: Id
  case: number
  api_info: number
  case_sort: number | null
  api_info_release: number | null
  release: number
  expected_update_time?: string
  create_time: string
}
export interface ApiCaseStepRecord extends Omit<ApiCaseStepSaved, 'case' | 'api_info'> {
  case: ApiCaseIdentity & { create_time: string; update_time: string }
  api_info: ApiInfoSaved
}
export interface ApiCaseStepConfigSaved {
  step_id: Id
  expected_update_time: string
  execution_config: { is_recovery?: boolean; case_headers_empty?: boolean; empty_header_scenario_ids?: number[] }
}

export interface ApiCaseParameterSaved extends Required<Omit<ApiCaseParameterPayload,
  'id' | 'case_detailed' | 'api_info' | 'protocol_expectation' | 'protocol_type' | 'body_type' |
  'is_case_headers' | 'result_data' | 'posterior_file' | 'expected_update_time' | 'release_id'>> {
  id: number
  case_detailed: number
  allow_failure: boolean
  is_test_point: boolean
  posterior_file: JsonObject | JsonValue[]
  expected_update_time?: string
}
export interface ApiCaseParameterRecord extends ApiCaseParameterSaved {
  create_time: string
  update_time: string
}
export interface ApiCaseDataFactoryQuery {
  case?: Id
  source_id?: Id
}
export interface ApiCaseFactorySaved {
  id: number
  source_type: number
  source_id: number
  template: number
  name: string | null
  stage: number
  sort: number
  field_overrides: JsonObject
  cleanup_strategy: number | null
  status: number
  update_user: number | null
  create_time: string
  update_time: string
}
export interface ApiCaseFactoryRecord extends Omit<ApiCaseFactorySaved, 'template' | 'update_user'> {
  case: number
  template: { id: number; name: string }
  update_user: UserReference | null
}

export interface ApiCaseFactoryPreviewRequest {
  template_id: Id
  field_overrides?: JsonObject
  context?: JsonObject
  test_object_id?: Id | null
  test_env?: number | null
}
export interface ApiCaseFactoryPreview {
  template: { id: number; name: string; alias: string }
  entity: { id: number; name: string; table_name: string; primary_key: string | null; unique_key: JsonValue }
  database: { id: number; name: string; db_type: number; host: string; port: number | null }
  resource_cleanup_preview: JsonValue
  payload: JsonObject
  output: JsonObject
  fields: Array<{
    name: string
    label: string
    platform_type: number
    nullable: boolean
    primary_key: boolean
    generator_type: number
    generator_config: JsonObject
    value: JsonValue
    valid: boolean
    message: string
  }>
  missing_fields: JsonValue[]
  all_missing_fields: JsonValue[]
  dependencies: JsonObject[]
  dependency_tree: JsonValue
  context: JsonObject
  configuration_valid: boolean
  runtime_context_required: boolean
  can_debug_run: boolean
  post_insert_updates: JsonObject[]
}
