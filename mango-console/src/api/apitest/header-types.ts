export type ApiHeaderId = number | string

export interface ApiHeaderQuery {
  id?: ApiHeaderId
  project_product?: ApiHeaderId
  project_product_id?: ApiHeaderId | null
  project_product__api_client_type__in?: string
  update_user__in?: string
  key?: string
  value?: string
  status?: number
  page?: number
  pageSize?: number
}

export interface ApiHeaderCreate {
  project_product: ApiHeaderId
  key: string
  value: string
  status?: number
}

export type ApiHeaderUpdate = Partial<ApiHeaderCreate> & { id: ApiHeaderId }

export interface ApiHeaderSaved extends ApiHeaderCreate {
  id: number
  project_product: number
  status: number
  update_user: number | null
  create_time: string
  update_time: string
}

export type ApiHeaderRow = Omit<ApiHeaderSaved, 'project_product' | 'update_user'> & {
  project_product: ProductCatalogRecord | null
  update_user: UserReference | null
}

export interface ApiConfigurationReferenceCase {
  case_id: number
  case_name: string
  scenario_tags: string[]
  case_people_name: string
  update_user_name: string
  update_time: string
  project_product_id: number
  project_product_name: string
}
import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { UserReference } from '@/api/user/profile-types'
