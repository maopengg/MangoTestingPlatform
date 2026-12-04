import { get, post, put, type Response } from '@/api/http'
import type { JsonValue } from '@/types/apitest/case'
import type { UserReference } from '@/api/user/profile-types'
import type { EvaluationAiProvider } from './ai'
import type { AssertionMethodParameter } from '@/types/assertion'

interface SystemConfigRecord {
  id: number | string
  key: string
  describe: string | null
  value: string | EvaluationAiProfile[] | null
  value_type: number | null
  group: string
  sort: number
  required: boolean
  is_enabled: boolean
  is_secret: boolean
  management_level: number
  placeholder: string | null
  create_time: string
  update_time: string
}

export interface EvaluationAiProfile {
  id: string
  name: string
  provider_type: EvaluationAiProvider
  base_url: string
  model: string
  api_key: string
  timeout: number
  enabled: boolean
}

export interface DatasourceRuntimeSnapshot {
  group: string
  connections: Array<number | string>
  budget: { connections: number }
  counts: Record<string, number>
  connection_waiting: boolean
  oldest_wait_seconds: number
  oldest_unknown_seconds: number
  admitted: number
  completed: number
}

export interface ListedSystemConfigRecord extends SystemConfigRecord {
  update_user: UserReference | null
  runtime_status?: DatasourceRuntimeSnapshot[]
  performance_notice?: string
}

export interface GroupedSystemConfigRecord extends SystemConfigRecord {
  update_user: number | null
  has_value: boolean
}

export interface SystemConfigGroup {
  key: string
  title: string
  items: GroupedSystemConfigRecord[]
}

export interface SystemConfigUpdate {
  id?: number | string
  key: string
  value: JsonValue
}

export interface MethodCacheParameter extends Omit<AssertionMethodParameter, 'v' | 'object_fields' | 'value_type' | 'input_type'> {
  v?: JsonValue
  value_type?: string | null
  input_type?: string | null
  object_fields?: AssertionMethodParameter['object_fields'] | null
}

export interface MethodCacheNode {
  value: string
  label: string
  children?: MethodCacheNode[]
  parameter?: MethodCacheParameter[] | null
  sort?: number
}

export interface MethodCacheGroup extends MethodCacheNode {
  children: MethodCacheNode[]
}

type MethodTreeCacheKey = 'select_value' | 'ass_select_value' | 'test_data_select_value'
export type MethodTreeCacheValue = MethodCacheGroup[] | Record<string, never>

interface SystemCacheValues {
  select_value: MethodTreeCacheValue
  ass_select_value: MethodTreeCacheValue
  test_data_select_value: MethodTreeCacheValue
  EVALUATION_AI_PROFILES: EvaluationAiProfile[]
}

interface SystemEmailTestResult {
  status: boolean
  message: string
}

export function postSystemEmailTest(recipient: string) {
  return post<SystemEmailTestResult>({ url: '/system/email/test', data: () => ({ recipient }) })
}

export function getSystemCacheData() {
  return get<ListedSystemConfigRecord[]>({
    url: 'system/cache/data',
    data: () => {
      return {}
    },
  })
}

export function getSystemCacheDataGrouped() {
  return get<SystemConfigGroup[]>({
    url: 'system/cache/data/grouped',
    data: () => {
      return {}
    },
  })
}

export function putSystemCacheData(data: SystemConfigUpdate[]) {
  return put<null>({
    url: 'system/cache/data',
    data: () => {
      return data
    },
  })
}

export function getSystemCacheDataKeyValue<Key extends keyof SystemCacheValues>(
  key: Key
): Promise<Response<SystemCacheValues[Key]>>
export function getSystemCacheDataKeyValue(key: string): Promise<Response<JsonValue>>
export function getSystemCacheDataKeyValue(key: string) {
  return get<JsonValue | SystemCacheValues[MethodTreeCacheKey] | EvaluationAiProfile[]>({
    url: 'system/cache/data/key/value',
    data: () => {
      return { key: key }
    },
  })
}

export function postSystemRuntimeCacheClear() {
  return post<null>({ url: 'system/cache/runtime/clear', data: () => ({}) })
}
