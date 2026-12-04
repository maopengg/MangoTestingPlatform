export type ApiEntityId = number | string
import type { ApiInfoListRecord, ApiInfoMcpBinding, ApiInfoBoundCase } from '@/api/apitest/info-types'
export type ApiInfoListRow = ApiInfoListRecord
export type McpBinding = ApiInfoMcpBinding
export interface ApiInfoMetadataRecord extends Omit<ApiInfoListRow, 'project_product' | 'module'> {
  project_product?: ApiEntityId | ApiInfoListRow['project_product']
  module?: ApiEntityId | ApiInfoListRow['module']
}
export interface ApiInfoDraft {
  project_product: ApiEntityId | ApiEntityId[] | null
  module: ApiEntityId | null
  name: string
  url: string
  protocol_type: string
  method: number | null
  body_type: string
  curl_command: string
  tool_name: string
}
export interface UserOption {
  value: ApiEntityId
  label: string
}
export type BoundApiCase = ApiInfoBoundCase
export interface GrpcService {
  id: ApiEntityId
  name?: string
  service_name?: string
  project_product_id?: ApiEntityId | null
  module_id?: ApiEntityId | null
}
export interface GrpcMethod {
  id: ApiEntityId
  full_method?: string
  name?: string
  client_streaming?: boolean
  server_streaming?: boolean
  imported_api_info_id?: ApiEntityId | null
}
export interface NavigationDefaults {
  projectProduct?: ApiEntityId | null
  module?: ApiEntityId | null
}
