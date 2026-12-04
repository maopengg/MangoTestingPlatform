import { deleted, get, post, put } from '@/api/http'
import { readApiOptionResponse, type ApiOption } from '@/api/option-response'

import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { UserReference } from '@/api/user/profile-types'
import type { PytestId } from './case-types'
import type { PytestRepository } from './repository'

export interface PytestProductImport {
  project_product: PytestId
  name: string
  file_name: string
  test_dir: string[]
  auto_type: number
  working_directory?: string | null
  pytest_config_path?: string | null
}
type PytestProductRepositoryInput = { repository: PytestId; repository_id?: PytestId }
  | { repository?: PytestId; repository_id: PytestId }

export interface PytestProductUpdate extends Partial<Omit<PytestProductImport, 'file_name'>> {
  id: number
  repository?: PytestId
  enabled?: boolean
}

export interface PytestProductSaved extends Required<Omit<PytestProductImport, 'project_product' | 'name'>> {
  id: number
  name: string | null
  project_product: number | null
  repository: number
  update_user: number | null
  init_file: string | null
  enabled: boolean
  create_time: string
  update_time: string
}

export interface PytestProductRecord extends Omit<PytestProductSaved, 'project_product' | 'repository' | 'update_user'> {
  project_product: ProductCatalogRecord | null
  repository: PytestRepository
  update_user: UserReference | null
  case_count: number
}

export interface PytestTestDirectoryOption {
  value: string
  label: string
  file_count: number
}

export const postPytestProductImport = (data: PytestProductImport & PytestProductRepositoryInput) =>
  post<PytestProductSaved>({ url: 'pytest/product/import', data: () => data })

export const deletePytestProduct = (id: number) =>
  deleted<null>({ url: 'pytest/product', data: () => ({ id }) })

export const getPytestProduct = (data: { page: number; pageSize: number; project_product?: string | number }) =>
  get<PytestProductRecord[]>({ url: 'pytest/product', data: () => data })

export const putPytestProduct = (data: PytestProductUpdate) =>
  put<PytestProductSaved>({ url: 'pytest/product', data: () => data })

export const getPytestProductTestDirectories = (id?: number, projectPath?: string, repositoryId?: number) =>
  get<PytestTestDirectoryOption[]>({
    url: 'pytest/product/test-directories',
    data: () => ({ id, project_path: projectPath, repository_id: repositoryId }),
  })

export const getPytestProductName = (projectProductId: number | string) =>
  get<ApiOption[]>({
    url: 'pytest/product/name',
    data: () => ({ project_product_id: projectProductId }),
  }).then(readApiOptionResponse)
