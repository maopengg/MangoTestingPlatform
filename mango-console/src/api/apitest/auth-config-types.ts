import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { UserReference } from '@/api/user/profile-types'
import type { ApiInfoListRecord } from './info-types'

type Id = number | string
export interface ApiAuthConfigQuery {
  id?: Id
  project_product?: Id
  project_product_id?: Id | null
  name?: string
  test_env?: Id
  test_env__in?: string
  status?: number
  status__in?: string
  auth_type?: number
  auth_type__in?: string
  refresh_mode?: number
  refresh_mode__in?: string
  last_refresh_status?: number
  last_refresh_status__in?: string
  update_user?: Id
  update_user__in?: string
  page?: number
  pageSize?: number
}
export interface ApiAuthSourceQuery {
  project_product: Id
  test_env: Id
}
export interface ApiAuthVariableQuery extends ApiAuthSourceQuery {
  keyword?: string
  page?: number
  pageSize?: number
}
export interface ApiAuthVariableOption {
  id: number
  name: string
  key: string
  type: number
  status: number
}
export interface ApiAuthConfigCreate {
  name: string
  project_product: Id
  test_env?: number | null
  status?: number
  auth_type?: number
  api_info?: Id | null
  target_address?: string | null
  public_variable_ids?: number[] | null
  custom_code?: string | null
  refresh_mode?: number
  token_ttl?: number | null
  refresh_margin?: number | null
  expire_notice_minutes?: number | null
  time_task?: Id | null
  notice_group?: Id | null
}
export type ApiAuthConfigUpdate = Partial<ApiAuthConfigCreate> & { id: Id }

export interface ApiAuthCache {
  id: number
  name: string
  cache_data: Record<string, unknown>
  expires_at: string | null
  remaining_minutes: number | null
  last_refresh_time: string | null
  last_refresh_status: number
  last_refresh_error: string | null
  refreshing: boolean
}

export interface ApiAuthConfigSaved extends Required<ApiAuthConfigCreate>,
  Omit<ApiAuthCache, 'remaining_minutes' | 'id' | 'name'> {
  id: number
  project_product: number
  api_info: number | null
  target_address: string
  public_variable_ids: number[]
  time_task: number | null
  notice_group: number | null
  update_user: number | null
  token_ttl: number
  refresh_margin: number
  expire_notice_minutes: number
  cache_keys: string[]
  expire_notice_sent_at: string | null
  refresh_lock_until: string | null
  create_time: string
  update_time: string
}
export interface ApiAuthConfigRecord extends Omit<ApiAuthConfigSaved,
  'project_product' | 'api_info' | 'time_task' | 'notice_group' | 'update_user'> {
  project_product: ProductCatalogRecord
  api_info: ApiInfoListRecord | null
  time_task: { id: number; name: string } | null
  notice_group: { id: number; name: string } | null
  update_user: UserReference | null
}
