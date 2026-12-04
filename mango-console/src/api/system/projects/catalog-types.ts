import type { UserReference, UserSavedRecord } from '@/api/user/profile-types'

export interface ProjectCatalogRecord {
  id: number
  name: string
  status: number
  update_user: UserSavedRecord | null
  create_time: string
  update_time: string
}

export interface ProductCatalogSaved {
  id: number
  name: string
  description: string
  project: number
  owners: number[]
  update_user: number | null
  ui_client_type: number
  api_client_type: number
  create_time: string
  update_time: string
}

export interface ProductCatalogRecord extends Omit<ProductCatalogSaved, 'project' | 'owners' | 'update_user'> {
  project: ProjectCatalogRecord
  owners: UserReference[]
  update_user: UserReference | null
}

export interface ProjectCatalogQuery {
  id?: number | string
  id__in?: string
  name?: string
  status__in?: string
  update_user__in?: string
  page?: number
  pageSize?: number
}

export interface ProductCatalogQuery {
  id?: number | string
  project?: number | string
  page?: number
  pageSize?: number
}

export interface ProductCatalogCreate {
  project: number | string
  name: string
  description: string
  owners: (number | string)[]
  ui_client_type?: number | string
  api_client_type?: number | string
}

export type ProductCatalogUpdate = Partial<ProductCatalogCreate> & { id: number | string }
