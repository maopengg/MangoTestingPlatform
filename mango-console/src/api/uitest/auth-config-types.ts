import type { SystemTimeRecord } from '@/api/system/operations/time'
import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { UserReference } from '@/api/user/profile-types'
import type { UiPageStepRecord } from './page-step-types'

export type UiAuthId = number | string

export interface UiAuthConfigQuery {
  id?: UiAuthId
  name?: UiAuthId
  project_product?: UiAuthId
  project_product_id?: UiAuthId
  test_env__in?: UiAuthId
  auth_type__in?: UiAuthId
  refresh_mode__in?: UiAuthId
  last_refresh_status__in?: UiAuthId
  update_user__in?: UiAuthId
  page?: number
  pageSize?: number
}

interface UiAuthCookie {
  name: string
  value: string
  domain?: string | null
  path?: string
  expires?: number | null
  httpOnly?: boolean
  secure?: boolean
  sameSite?: string | null
}
interface UiAuthStorageItem {
  origin: string
  key: string
  value: string
}
export interface UiAuthCacheConfig {
  cookies: UiAuthCookie[]
  local_storage: UiAuthStorageItem[]
  session_storage: UiAuthStorageItem[]
  headers: Record<string, string>
  storage_state?: {
    cookies: UiAuthCookie[]
    origins: Array<{ origin: string; localStorage: Array<{ name: string; value: string }> }>
  } | null
}

export interface UiAuthConfigCreate {
  project_product: UiAuthId
  test_env: UiAuthId
  name: string
  auth_type?: number
  status?: number
  refresh_mode?: number
  token_ttl?: number
  expire_notice_minutes?: number
  page_step?: UiAuthId | null
  time_task?: UiAuthId | null
  notice_group?: UiAuthId | null
  custom_code?: string | null
  manual_config?: Record<string, unknown>
  auto_auth_config?: Record<string, unknown>
  api_config?: Record<string, unknown>
}

export type UiAuthConfigUpdate = Partial<UiAuthConfigCreate> & { id: UiAuthId }

export interface UiAuthConfigSaved extends Omit<Required<UiAuthConfigCreate>, 'test_env'> {
  id: number
  project_product: number
  test_env: number | null
  page_step: number | null
  time_task: number | null
  notice_group: number | null
  update_user: number | null
  cache_data: UiAuthCacheConfig
  expires_at: string | null
  expire_notice_sent_at: string | null
  last_refresh_time: string | null
  last_refresh_status: number
  last_refresh_error: string | null
  refreshing: boolean
  refresh_lock_until: string | null
  create_time: string
  update_time: string
}

export interface UiAuthConfigRecord extends Omit<UiAuthConfigSaved,
  'project_product' | 'page_step' | 'time_task' | 'notice_group' | 'update_user'
> {
  project_product: ProductCatalogRecord
  page_step: UiPageStepRecord | null
  time_task: SystemTimeRecord | null
  notice_group: {
    id: number
    project: number
    update_user: number | null
    name: string
    mail: string[]
    feishu: string | null
    dingding: string | null
    work_weixin: string | null
    create_time: string
    update_time: string
  } | null
  update_user: UserReference | null
}

export interface UiAuthCachePreview extends Pick<UiAuthConfigSaved,
  'id' | 'name' | 'auth_type' | 'expires_at' | 'last_refresh_time' |
  'last_refresh_status' | 'last_refresh_error' | 'refreshing'
> {
  cache_data: UiAuthCacheConfig | Record<string, never>
  remaining_minutes: number | null
}

export interface UiAuthTaskResult {
  task_id: number | string
  task_status: string
}
