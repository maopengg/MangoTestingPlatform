import { deleted, get, post, put } from '@/api/http'
import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { UserReference } from '@/api/user/profile-types'

export interface TestTargetConfig {
  default: string
  selector: string
  mapping: Record<string, string>
}

type TargetId = number | string
export interface TestObjectQuery {
  id?: TargetId
  id__in?: string
  name?: string
  project_product?: TargetId
  environment?: TargetId
  environment__in?: string
  auto_type?: TargetId
  auto_type__in?: string
  update_user?: TargetId
  update_user__in?: string
  page?: number
  pageSize?: number
}

export interface TestObjectCreate {
  project_product: TargetId
  name: string
  environment: TargetId
  auto_type?: TargetId
  value?: string
  target_config?: Partial<TestTargetConfig>
  db_c_status?: number
  db_rud_status?: number
}

export type TestObjectUpdate = Partial<TestObjectCreate> & { id: TargetId }

export interface TestObjectSaved {
  id: number
  project_product: number
  name: string
  environment: number
  auto_type: number
  value: string
  target_config: Partial<TestTargetConfig>
  db_c_status: number
  db_rud_status: number
  update_user: number | null
  create_time: string
  update_time: string
}

export interface TestObjectListRecord extends Omit<TestObjectSaved, 'project_product' | 'update_user'> {
  project_product: ProductCatalogRecord
  update_user: UserReference | null
  network_test_addresses: Array<{ label: string; value: string }>
}

export interface TestObjectProbeResult {
  address: string
  connected: boolean
  host: string
  port: number | null
  resolved_ips: string[]
  elapsed_ms: number
  message: string
}

export function testObjectConnection(id: number, address: string) {
  return post<TestObjectProbeResult>({ url: '/system/test/object/test', data: { id, address }, timeout: 10000 })
}

export function getUserTestObject(data: TestObjectQuery) {
  return get<TestObjectListRecord[]>({
    url: '/system/test/object',
    data: () => {
      return data
    },
  })
}

export function postUserTestObject(data: TestObjectCreate) {
  return post<TestObjectSaved>({
    url: '/system/test/object',
    data: () => {
      return data
    },
  })
}

export function putUserTestObject(data: TestObjectUpdate) {
  return put<TestObjectSaved>({ url: '/system/test/object',
    data: () => {
      return data
    },
  })
}

export function deleteUserTestObject(id: number | string[] | number[]) {
  return deleted<null>({
    url: '/system/test/object',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function putUserTestObjectPutStatus(data: { id: TargetId; db_c_status?: number; db_rud_status?: number }) {
  return put<null>({
    url: '/system/test/object/status',
    data: () => {
      return data
    },
  })
}
