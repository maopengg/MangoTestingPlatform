import type { ModuleListRecord } from '@/api/system/projects/module-types'
import type { UserReference, UserSavedRecord } from '@/api/user/profile-types'
import type { PytestProductRecord } from './product'
import type { PytestExecutionTarget } from './case'

export type PytestId = string | number
export type PytestPublicationStatus = 'prepublished' | 'published' | 'unpublished'

type CaseFilter = 'id' | 'module' | 'level' | 'scenario_layer' | 'scenario_type' | 'status' |
  'file_status' | 'source_status' | 'asset_status' | 'case_people' | 'update_user' |
  'project_product' | 'project_product__project_product_id'

export type PytestCaseQuery = Partial<Record<CaseFilter | `${CaseFilter}__in`, PytestId | null>> & {
  publication_status?: string
  publication_status__in?: string
  scenario_tags?: string[]
  name?: string
  file_path?: string
  file_path__startswith?: string
  file_path__exact?: string
  page?: number
  pageSize?: number
}

export interface PytestDirectoryQuery extends PytestCaseQuery {
  project_product_id?: PytestId | null
  repository_id?: PytestId | null
  pytest_project_id?: PytestId | null
  module_ids?: string
  keyword?: string
}

export interface PytestCaseCreate {
  name: string
  file_name: string
  file_path: string
  project_product?: PytestId | null
  module?: PytestId | null
  case_people?: PytestId | null
  level?: number
  scenario_layer?: number
  scenario_type?: number
  scenario_tags?: string[]
  scenario_description?: string | null
  status?: number
  asset_status?: number
  feature_file_path?: string | null
  file_status?: number
}

export type PytestCaseUpdate = Partial<Omit<PytestCaseCreate, keyof PytestCaseBatchChanges>> & PytestCaseBatchChanges & { id: PytestId }
export type PytestCaseBatchChanges = Partial<Pick<PytestCaseCreate, 'name' | 'module' |
  'scenario_description' | 'case_people'> & {
  asset_status: PytestId | null
  level: PytestId | null
  scenario_layer: PytestId | null
  scenario_type: PytestId | null
  scenario_tags: string[]
}>

export interface PytestCaseSaved extends Required<PytestCaseCreate> {
  id: number
  project_product: number | null
  module: number | null
  case_people: number | null
  update_user: number | null
  publication_status: PytestPublicationStatus
  source_status: number
  source_hash: string | null
  source_commit: string | null
  first_seen_commit: string | null
  last_seen_commit: string | null
  last_seen_time: string | null
  missing_since: string | null
  previous_file_path: string | null
  file_update_time: string
  create_time: string
  update_time: string
}

export interface PytestCaseRecord extends Omit<PytestCaseSaved, 'project_product' | 'module' | 'case_people' | 'update_user'> {
  project_product: PytestProductRecord | null
  module: ModuleListRecord | null
  case_people: UserSavedRecord | null
  update_user: UserReference | null
  is_product_owner: boolean
}

export interface PytestCaseSync {
  project_id: number
  created_count: number
  updated_count: number
  changed_count: number
  restored_count: number
  renamed_count: number
  deleted_mark_count: number
}

interface PytestDirectoryNodeBase {
  key: string
  title: string
  path: string
  breadcrumb: string[]
  repository_id: number
  case_count: number
}
export type PytestDirectoryNode = PytestDirectoryNodeBase & ({
  type: 'repository' | 'project' | 'directory'
  pytest_project_id: number | null
  children: PytestDirectoryNode[]
} | {
  type: 'file'
  case_id: number
  repository_name: string
  pytest_project_id: number
  pytest_project_name: string
  source_status: number
  asset_status: number
  children: []
})

export interface PytestCaseInference {
  inferred_count: number
  predictions: Array<Required<Pick<PytestCaseCreate, 'name' | 'asset_status' | 'level' |
    'scenario_layer' | 'scenario_type' | 'scenario_tags'>> & {
    id: number
    module: number | null
    scenario_description: string
  }>
}

interface PytestSourceSnapshot {
  version: number
  repository_id: number
  repository_name: string
  pytest_project_id: number
  pytest_project_name: string | null
  branch: string | null
  commit_hash: string
  project_path: string
  working_directory: string
  pytest_config_path: string | null
  file_path: string
  nodeid: string | null
}

export interface PytestDispatchRecord extends Omit<PytestSourceSnapshot, 'version' | 'branch' | 'nodeid'> {
  dispatch_id: string
  send_user: string
  test_suite_details: PytestId | null
  test_suite_id: PytestId | null
  id: number
  name: string
  project_product: number
  project_product_name: string
  module_name: string | null
  test_env: number
  case_people: string
  source_snapshot: PytestSourceSnapshot
  git_url: string
  git_username: string | null
  git_provider: string
  git_api_base_url: string | null
  git_project: string | number
  git_ref: string
  nodeid: string | null
  node_type: PytestExecutionTarget['node_type'] | null
  class_name: string | null
  method_name: string | null
  parameter_id: string | null
}

export interface PytestCaseBatchResult {
  case_ids: number[]
  test_env: number
  test_suite_id: PytestId
  execution_group_count: number
  repository_count: number
  execution_groups: Array<{
    repository_id: number
    repository_name: string
    pytest_project_id: number
    pytest_project_name: string | null
    branch: string | null
    commit_hash: string | null
    test_env: number
    case_ids: number[]
  }>
}

export interface PytestPublicationReview {
  id: number
  name: string
  owner: string
  product: string
  module: string
  status: number
  publication_status: PytestPublicationStatus
  scenario_tags: string[]
  description: string
  revision: null
  steps: string[]
  step_details: []
  eligibility_reasons: string[]
  source_status: string | null
  asset_status: string | null
  sql_count: number
  factory_count: number
  custom_count: number
  public_count: number
  configuration_items: Array<{ label: string; content: string | null }>
  configuration_details?: []
  latest_execution: {
    id: PytestId
    status: number
    create_time: string | null
    test_env: number
    api_case_revision_id: number | null
    matches_revision: null
  } | null
}
