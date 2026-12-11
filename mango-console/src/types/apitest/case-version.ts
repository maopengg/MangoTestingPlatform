export type ApiCasePublicationStatus =
  | 'unpublished'
  | 'prepublished'
  | 'published'
export type ApiCaseReleaseStatus = 'published' | 'deprecated' | 'retired'

export interface ApiCasePublicationReadModel {
  draft_version_id: number | null
  published_release_id: number | null
  published_version_label: string | null
  prepublished_release_id: number | null
  publication_status: ApiCasePublicationStatus
  has_unpublished_changes: boolean
  is_product_owner?: boolean
  has_product_owner?: boolean
}

export interface ApiCaseVersionListRow extends ApiCasePublicationReadModel {
  id: number
  name: string
  status?: number
  update_time?: string
  expected_update_time?: string
  list_result?: {
    status: number | null
    phase?: string | null
    state: 'executed' | 'not_run' | 'needs_validation'
    trace_id: string | null
    release_id: number | null
    test_env: number | null
    started_at: string | null
    version_token: string
    is_active?: boolean
  }
  project_product?: {
    id: number
    name: string
    project?: {
      id: number
      name: string
    }
  }
  disabled?: boolean
}

export interface ApiCaseRelease {
  id: number
  api_case: number
  version_no: number | null
  version_label: string
  status: ApiCaseReleaseStatus | 'draft' | 'prepublished' | 'frozen'
  parent_version: number | null
  create_time: string
  published_by: number | null
  published_by_name: string | null
  published_at: string | null
  expected_update_time: string
}

export interface ApiCaseVersionStep extends Record<string, unknown> {
  id: number
  api_info: number
  api_info_name: string
  api_info_configuration: Record<string, unknown>
  api_info_release_id: number | null
  case_sort: number
  execution_config: Record<string, unknown>
  parameters: import('@/views/apitest/case/details/types').ApiCaseScenario[]
}

export interface ApiCaseVersionDetail extends ApiCaseRelease {
  case_id: number
  release_id: number
  configuration: Record<string, unknown>
  steps: ApiCaseVersionStep[]
  factory_configs: Record<string, unknown>[]
}

export interface ApiCaseBatchExecutionItem {
  case_id: number
  case_release_id: number
  version_label: string
}

export interface ApiCaseBatchRunRequestItem {
  case_id: number
  case_release_id: number
}

export interface ApiCaseTaskReleaseOption {
  release_id: number
  version_no: number
  version_label: string
  status: ApiCaseReleaseStatus
  is_current?: boolean
}

export interface ApiCaseTaskCandidate {
  key: number | string
  title: string
  published_release_id: number | null
  release_options: ApiCaseTaskReleaseOption[]
}

export interface ApiCaseTaskBindingPlan {
  items: ApiCaseBatchRunRequestItem[]
  blocked: ApiCaseBlockedExecutionItem[]
}

export interface ApiCaseBlockedExecutionItem {
  case_id: number
  case_name: string
  reason: string
}

export interface ApiCaseBatchExecutionPlan {
  executable: ApiCaseBatchExecutionItem[]
  blocked: ApiCaseBlockedExecutionItem[]
}

export interface ApiCasePublicationMeta {
  label: string
  color: string
}

export interface ApiCaseVersionCommand {
  case_id: number
  expected_update_time: string
  release_id?: number
}
