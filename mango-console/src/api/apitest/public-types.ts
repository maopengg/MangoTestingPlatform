import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { UserReference } from '@/api/user/profile-types'

type Id = number | string
export interface ApiPublicQuery {
  id?: Id
  project_product?: Id
  project_product_id?: Id | null
  name?: string
  key?: string
  value?: string
  type?: number
  type__in?: string
  test_env?: Id
  test_env__in?: string
  update_user?: Id
  update_user__in?: string
  status?: number
  status__in?: string
  tag?: string
  untagged?: boolean
  tag_summary?: boolean
  page?: number
  pageSize?: number
}
export interface ApiPublicCreate {
  project_product: Id
  name: string
  key: string
  value: string
  type?: number
  tags?: string[]
  test_envs?: Id[]
  test_env?: Id | null
  datasource_alias?: Id | null
  status?: number
}
export type ApiPublicUpdate = Partial<ApiPublicCreate> & { id: Id }
export interface ApiPublicSaved extends Required<ApiPublicCreate> {
  id: number
  project_product: number
  test_env: number | null
  test_envs: number[]
  datasource_alias: number | null
  update_user: number | null
  create_time: string
  update_time: string
}
export interface ApiPublicRecord extends Omit<ApiPublicSaved, 'project_product' | 'datasource_alias' | 'update_user'> {
  project_product: ProductCatalogRecord
  datasource_alias: { id: number; name: string; status: number; db_type: number } | null
  update_user: UserReference | null
  test_env_titles: string[]
}
export interface ApiPublicTagSummary {
  total: number
  untagged: number
  items: Array<{ name: string; count: number }>
}
export interface ApiPublicTagUpdate {
  ids: Id[]
  tags: string[]
  tag_operation: number
}
