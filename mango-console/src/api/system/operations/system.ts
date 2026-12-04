import { get, post, type Response } from '@/api/http'
import type { ApiOption } from '@/api/option-response'
import type { AssertionMethodParameter, AssertionMethodScope } from '@/types/assertion'
import type { MethodCacheGroup, MethodTreeCacheValue } from './cache-data'
import type { JsonValue } from '@/types/apitest/case'

export interface ExecutionSceneConstraints {
  exclusive_tags: string[]
  exclusive_pairs: string[][]
  description: string
}

export interface SystemEnumCatalog {
  enum_version: string
  execution_scene_constraints: ExecutionSceneConstraints
  data_source_type_category: Record<number, number>
  assertion_result_display_max_length: number
  [key: string]: string | number | ApiOption[] | Record<number, number> | ExecutionSceneConstraints
}

interface CatalogEntry {
  value: string
  label: string
}

export interface MethodCatalogItem extends CatalogEntry {
  parameter: Array<Omit<AssertionMethodParameter, 'object_fields'> & {
    object_fields?: AssertionMethodParameter['object_fields'] | null
  }> | null
  sort: number
}

export interface MethodCatalogGroup<T> extends CatalogEntry {
  children: T[]
}

type RandomMethodCatalog = MethodCatalogGroup<MethodCatalogGroup<MethodCatalogItem>>[]

interface AssertionCatalogMetadata {
  scope: AssertionMethodScope
  testable: boolean
}

export type AssertionCatalogItem = Omit<MethodCatalogItem, 'parameter' | 'sort'> & AssertionCatalogMetadata & {
  parameter: NonNullable<MethodCatalogItem['parameter']>
  test_disabled_reason: string
  sort?: number
}
type AssertionCatalogClass = MethodCatalogGroup<AssertionCatalogItem> & AssertionCatalogMetadata
type AssertionCatalog = Array<MethodCatalogGroup<AssertionCatalogClass> & AssertionCatalogMetadata>

interface AssertionTestOutcome {
  status: boolean
  message: string
}

export interface AssertionGroupTestOutcome extends AssertionTestOutcome {
  groups: Array<{
    name: string
    logic: 'AND' | 'OR'
    status: boolean
    items: Array<AssertionTestOutcome & {
      method: string
      label: string
      actual: JsonValue
      expect: JsonValue
    }>
  }>
}

interface AssertionTestRequest {
  method: string
  actual?: unknown
  expect?: unknown
}

export interface GroupedAssertionTestRequest {
  assertions: Array<{
    name: string
    logic: 'AND' | 'OR'
    items: Array<AssertionTestRequest & Record<string, unknown>>
  }>
}

interface DebugLogSettings {
  is_debug: boolean
  level: string
  service: string
  instance: string
  scope: 'current_process'
}

type MethodCacheType = 'test_data' | 'api_assertion' | 'ui_operation'
interface MethodCacheRefreshResult {
  test_data?: { status: true; cache_key: 'test_data_select_value'; value: RandomMethodCatalog }
  api_assertion?: { status: true; cache_key: 'ass_select_value'; value: MethodCacheGroup[] }
  ui_operation?: { status: boolean; message: string; cache_key: 'select_value'; value: MethodTreeCacheValue }
}

export function getSystemEnum() {
  return get<SystemEnumCatalog>({
    url: '/system/enum',
    data: () => {
      return {}
    },
  })
}

export function getSystemEnumShare() {
  return get<SystemEnumCatalog>({
    url: '/system/enum/share',
    data: () => {
      return {}
    },
  })
}

export function getSystemRandomList() {
  return get<RandomMethodCatalog>({
    url: '/system/variable/random/list',
    data: () => {
      return {}
    },
  })
}

export function getSystemRandomData(name: string) {
  return get<string>({
    url: '/system/variable/value',
    data: () => {
      return { name: name }
    },
  })
}

export function getSystemAssertionList() {
  return get<AssertionCatalog>({
    url: '/system/assertion/list',
    data: () => {
      return {}
    },
  })
}

export function postSystemAssertionTest(data: GroupedAssertionTestRequest): Promise<Response<AssertionGroupTestOutcome>>
export function postSystemAssertionTest(data: AssertionTestRequest): Promise<Response<AssertionTestOutcome>>
export function postSystemAssertionTest(data: GroupedAssertionTestRequest | AssertionTestRequest) {
  return post<AssertionTestOutcome | AssertionGroupTestOutcome>({
    url: '/system/assertion/test',
    data: () => data,
  })
}

export function postSystemSetDebugLog(is_debug: boolean) {
  return post<DebugLogSettings>({
    url: '/system/set/debug/log',
    data: () => {
      return { is_debug: is_debug }
    },
  })
}

export function postSystemMethodCacheRefresh(type: MethodCacheType | 'all') {
  return post<MethodCacheRefreshResult>({
    url: '/system/method/cache/refresh',
    data: () => {
      return { type }
    },
  })
}
