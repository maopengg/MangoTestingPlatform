import type { ApiOption } from '@/api/option-response'
import type { ProductCatalogSaved } from './catalog-types'
import type { UserReference } from '@/api/user/profile-types'

export interface ModuleNameOption extends ApiOption {
  level: number | null
  parent_id: number | null
  path: string
}

export interface ModuleListQuery {
  project_product?: number | string
  id?: number | string
  parent?: number | string
  level?: number
  name?: string
  page?: number
  pageSize?: number
}

export interface ModuleCreate {
  name: string
  project_product: number | string
  parent?: number | string | null
  level?: number | null
  sort?: number
}

export type ModuleUpdate = Partial<ModuleCreate> & { id: number | string }

export interface ModulePathCreate {
  project_product: number | string
  level_1_name: string
  level_2_name: string
  level_3_name: string
  sort?: number
}

export interface ModuleSavedRecord {
  id: number
  name: string
  parent: number | null
  project_product: number
  update_user: number | null
  level: number | null
  sort: number
  full_path: string
  superior_module_1: string | null
  superior_module_2: string | null
  create_time: string
  update_time: string
}

export interface ModuleListRecord extends Omit<ModuleSavedRecord, 'project_product' | 'parent' | 'update_user'> {
  project_product: ProductCatalogSaved
  parent: ModuleListRecord | null
  update_user: UserReference | null
}

export interface ModuleTreeNode extends ApiOption {
  id: number
  name: string
  level: number
  sort: number
  parent_id: number | null
  project_product_id: number
  children: ModuleTreeNode[]
}
