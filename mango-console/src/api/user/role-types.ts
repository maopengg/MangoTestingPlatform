import type { ApiOption } from '@/api/option-response'
import type { PermissionMenuRoute } from './menu'
import type { UserReference } from './profile-types'

export type RoleId = number | string

export interface RoleCreate {
  name: string
  description?: string | null
}

export interface RoleUpdate extends Partial<RoleCreate> {
  id: RoleId
}

export interface RoleQuery {
  id?: RoleId
  name?: string
  page?: number
  pageSize?: number
}

export interface RoleRecord {
  id: number
  name: string
  description: string | null
  create_time: string
  update_time: string
  update_user: number | null
  update_user_info: UserReference | null
}

export interface RoleOption extends ApiOption {
  description: string | null
}

export type EndpointEffect = 'endpoint_allow' | 'endpoint_deny'
export type EndpointOverrides = Record<string, EndpointEffect>

export interface EndpointPermission {
  id: string
  protocol: 'http' | 'mcp'
  method: string
  name: string
  description: string
  urls: string[]
  fixed: boolean
  fixed_enabled: boolean
  fixed_reason: string
}

export interface EndpointGroup {
  menu_key: string
  endpoints: EndpointPermission[]
}

export interface RoleEndpointGroup extends Omit<EndpointGroup, 'endpoints'> {
  endpoints: Array<EndpointPermission & { fixed_category: string | null }>
}

export type RolePermissionMenuNode =
  | Omit<PermissionMenuRoute, 'actions' | 'children'> & { children?: RolePermissionMenuNode[] }
  | { permissionKey: string; menuName: string; displayOnly: true; children: RolePermissionMenuNode[] }

export interface RolePermissionSelection {
  menu_keys: string[]
  endpoint_permissions: EndpointOverrides
}

export interface RolePermissionSnapshot extends RolePermissionSelection {
  tree: RolePermissionMenuNode[]
  endpoint_groups: RoleEndpointGroup[]
}

export interface RolePermissionUpdate extends RolePermissionSelection {
  role_id: RoleId
}
