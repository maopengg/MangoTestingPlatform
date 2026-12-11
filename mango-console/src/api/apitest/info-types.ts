export type ApiInfoId = number | string

export interface ApiInfoListQuery {
  id?: ApiInfoId
  page?: number
  pageSize?: number
  summary?: boolean
  project_product?: ApiInfoId
  module?: ApiInfoId
  name?: string
  url?: string
  protocol_type?: string
  id__in?: string
  module__in?: string
  method?: number
  method__in?: string
  protocol_type__in?: string
  status?: number
  status__in?: string
  update_user?: ApiInfoId
  update_user__in?: string
  project_product__api_client_type?: number
  project_product__api_client_type__in?: string
  bound_case_count_min?: number
  bound_case_count_max?: number
}

export interface ApiInfoMcpBinding {
  tool_name?: string
  tool_type?: string
  tool_enabled?: boolean
  transport_type?: number
  [key: string]: unknown
}

export interface ApiInfoListRecord {
  id: ApiInfoId
  name: string
  url: string
  protocol_type: string
  method: number | null
  body_type?: string
  status: number
  bound_case_count?: number
  project_product?: {
    id: ApiInfoId
    name: string
    api_client_type?: number
    project?: { id: ApiInfoId; name: string }
  } | null
  module?: { id: ApiInfoId; name?: string; full_path?: string } | null
  update_user?: { id: ApiInfoId; name: string; username?: string } | null
  create_time?: string
  update_time?: string
  publication_status?: 'unpublished' | 'published' | 'draft_changed'
  published_release_id?: ApiInfoId | null
  draft_release_id?: ApiInfoId | null
  published_version_no?: number | null
  published_version_label?: string | null
  has_unpublished_changes?: boolean
  mcp_binding?: ApiInfoMcpBinding | null
}

export interface ApiInfoBoundCase {
  case_id: ApiInfoId
  case_name: string
  scenario_tags?: Array<number | string>
  project_product_id?: ApiInfoId | null
  case_people_name?: string | null
  update_user_name?: string | null
  update_time?: string | null
}

export interface ApiInfoEditableConfig {
  protocol_type?: string
  method?: number | null
  body_type?: string
  headers?: Record<string, unknown> | unknown[] | null
  params?: string | null
  is_text_params?: number
  body_config?: Record<string, unknown> | null
  sse_config?: Record<string, unknown> | null
  mcp_binding?: ApiInfoMcpBinding | null
  mcp_config?: Record<string, unknown> | null
  grpc_config?: Record<string, unknown> | null
  posterior_json_path?: Array<{ key: string; value: string }>
  posterior_re?: Array<{ key: string; value: string }>
  posterior_func?: string | null
  status?: number
}

export interface ApiInfoCreate extends ApiInfoEditableConfig {
  name: string
  project_product: ApiInfoId
  module: ApiInfoId
  url: string
}
export type ApiInfoUpdate = Partial<ApiInfoCreate> & { id: ApiInfoId }
export type ApiInfoCurlImport = Pick<ApiInfoCreate, 'name' | 'project_product' | 'module'> & { curl_command: string }

export interface ApiInfoSaved extends ApiInfoEditableConfig {
  id: ApiInfoId
  name: string
  url: string
  project_product: number
  module: number
  update_user: number | null
  create_time: string
  update_time: string
}
export type ApiInfoDetail = ApiInfoListRecord & ApiInfoEditableConfig

export interface ApiInfoExecutionVersion {
  release_id?: ApiInfoId
}
export interface GrpcDefinitionQuery {
  id?: ApiInfoId
  service?: ApiInfoId
  project_product?: ApiInfoId
  name?: string
  status?: number
  page?: number
  pageSize?: number
}
export interface GrpcServiceDefinition {
  id: number
  name: string
  package: string | null
  service_name: string
  project_product: number | null
  module: number | null
  proto_file: number | null
  descriptor_file: number | null
  proto_content_hash: string | null
  reflection_enabled: boolean
  tls_enabled: boolean
  status: number
  last_sync_time: string | null
  last_error: string | null
  create_time: string
  update_time: string
}
export interface GrpcMethodDefinition {
  id: number
  service: number
  name: string
  full_method: string
  request_message: string
  response_message: string
  client_streaming: boolean
  server_streaming: boolean
  request_json_schema: Record<string, unknown> | null
  response_json_schema: Record<string, unknown> | null
  default_request: Record<string, unknown> | null
  imported_api_info_id: ApiInfoId | null
  status: number
  create_time: string
  update_time: string
}
export interface GrpcMethodSyncResult {
  service_id: number
  created: number
  updated: number
  method_ids: number[]
  proto_hash: string
}
export interface GrpcMethodImport {
  grpc_method_id: ApiInfoId
  project_product_id: ApiInfoId
  module_id: ApiInfoId
  grpc_target?: string
  grpc_config?: Record<string, unknown>
}
export interface GrpcMethodImportResult extends ApiInfoDetail {
  api_info_id: ApiInfoId
  revision_id: null
  revision_no: null
  publication_status: 'unpublished'
  next_step: string
}
