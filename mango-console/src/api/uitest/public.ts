import { deleted, get, post, put } from '@/api/http'
import type { ApiConfigurationReferenceCase } from '@/api/apitest/header-types'
import type { DataFactoryDatasourceAliasRecord } from '@/api/data-factory/types'
import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { UserReference } from '@/api/user/profile-types'

type VariableId = number | string

export interface UiPublicQuery {
  page?: number
  pageSize?: number
  id?: VariableId
  name?: string
  key?: string
  value?: string
  type__in?: string
  update_user__in?: string
  project_product?: VariableId
  project_product_id?: VariableId
  test_envs?: string
  tag?: string
  untagged?: boolean
  tag_summary?: boolean
}

export interface UiPublicCreate {
  project_product: VariableId
  type: number
  name: string
  key: string
  value: string
  test_env?: number | null
  test_envs?: VariableId[]
  tags?: string[]
  datasource_alias?: VariableId | null
  status?: number
}

export type UiPublicUpdate = Partial<UiPublicCreate> & { id: VariableId }

export interface UiPublicSaved extends Required<UiPublicCreate> {
  id: number
  project_product: number
  datasource_alias: number | null
  test_envs: number[]
  update_user: number | null
  create_time: string
  update_time: string
}

export interface UiPublicRecord extends Omit<UiPublicSaved, 'project_product' | 'datasource_alias' | 'update_user'> {
  project_product: ProductCatalogRecord
  datasource_alias: DataFactoryDatasourceAliasRecord | null
  update_user: UserReference | null
  test_env_titles: string[]
}

export interface UiPublicTagSummary {
  total: number
  untagged: number
  items: Array<{ name: string; count: number }>
}

interface UiPublicTagUpdate {
  ids: VariableId[]
  tags: string[]
  tag_operation: number
}

export function getUiPublicReferenceCounts(ids: Array<string | number>) {
  return get<Record<string, number>>({ url: '/ui/public/reference-counts', data: () => ({ ids: ids.join(',') }) })
}
export function getUiPublicReferenceCases(id: string | number, page = 1, pageSize = 20) {
  return get<ApiConfigurationReferenceCase[]>({ url: '/ui/public/reference-cases', data: () => ({ id, page, pageSize }) })
}

export function getUiPublic(data: UiPublicQuery) {
  return get<UiPublicRecord[] | UiPublicTagSummary>({
    url: '/ui/public',
    data: () => {
      return data
    },
  })
}

export function postUiPublic(data: UiPublicCreate) {
  return post<UiPublicSaved>({
    url: '/ui/public',
    data: () => {
      return data
    },
  })
}

export function putUiPublic(data: UiPublicUpdate | UiPublicTagUpdate) {
  return put<UiPublicSaved | { count: number }>({
    url: '/ui/public',
    data: () => {
      return data
    },
  })
}

export function deleteUiPublic(id: number | string | Array<number | string>) {
  return deleted<null>({
    url: '/ui/public',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function putUiPublicPutStatus(id: number | string, status: number) {
  return put<null>({
    url: '/ui/public/status',
    data: () => {
      return {
        id: id,
        status: status,
      }
    },
  })
}
