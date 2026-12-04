import { deleted, get, post, put } from '@/api/http'
import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { UserReference } from './profile-types'

export type DepartmentId = number | string

export interface DepartmentCreate {
  name: string
  status?: number
  description?: string | null
}

export interface DepartmentUpdate extends Partial<DepartmentCreate> {
  id: DepartmentId
}

export interface DepartmentQuery {
  id?: DepartmentId
  name?: string
  status?: number
  page?: number
  pageSize?: number
}

export interface DepartmentAuditFields {
  id: number
  create_time: string
  update_time: string
  update_user: number | null
  update_user_info: UserReference | null
}

export interface DepartmentRecord extends DepartmentAuditFields {
  name: string
  status: number
  description: string | null
}

export interface DepartmentProductScopeRecord extends DepartmentAuditFields {
  department: number
  project_product: ProductCatalogRecord
}

export function getUserDepartment(data: DepartmentQuery) {
  return get<DepartmentRecord[]>({
    url: '/user/department',
    data: () => data,
  })
}

export function postUserDepartment(data: DepartmentCreate) {
  return post<DepartmentRecord>({
    url: '/user/department',
    data: () => data,
  })
}

export function putUserDepartment(data: DepartmentUpdate) {
  return put<DepartmentRecord>({
    url: '/user/department',
    data: () => data,
  })
}

export function deleteUserDepartment(id: number | string | string[] | number[]) {
  return deleted<null>({
    url: '/user/department',
    data: () => ({ id }),
  })
}

export function getUserDepartmentProductScope(departmentId: DepartmentId) {
  return get<DepartmentProductScopeRecord[]>({
    url: '/user/department/product-scope',
    data: () => ({
      department_id: departmentId,
    }),
  })
}

export function putUserDepartmentProductScope(data: { department_id: DepartmentId; project_product_ids: DepartmentId[] }) {
  return put<null>({
    url: '/user/department/product-scope',
    data: () => data,
  })
}
