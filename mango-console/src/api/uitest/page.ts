import { type ApiOption, readApiOptionResponse } from '@/api/option-response'
import { deleted, get, post, put } from '@/api/http'
import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { ModuleSavedRecord } from '@/api/system/projects/module-types'
import type { UserReference } from '@/api/user/profile-types'

export type UiPageId = number | string

export interface UiPageQuery {
  page?: number
  pageSize?: number
  id?: UiPageId
  name?: string
  url?: string
  project_product?: UiPageId
  module?: UiPageId
  project_product__ui_client_type__in?: string
  update_user__in?: string
}

export interface UiPageCreate {
  project_product: UiPageId
  module: UiPageId
  name: string
  url: string
}

export type UiPageUpdate = Partial<UiPageCreate> & { id: UiPageId }

export interface UiPageSaved extends UiPageCreate {
  id: number
  project_product: number
  module: number
  update_user: number | null
  create_time: string
  update_time: string
}

export interface UiPageRecord extends Omit<UiPageSaved, 'project_product' | 'module' | 'update_user'> {
  project_product: ProductCatalogRecord
  module: ModuleSavedRecord
  update_user: UserReference | null
}

export function getUiPage(data: UiPageQuery) {
  return get<UiPageRecord[]>({
    url: '/ui/page',
    data: () => {
      return data
    },
  })
}

export function postUiPage(data: UiPageCreate) {
  return post<UiPageSaved>({
    url: '/ui/page',
    data: () => {
      return data
    },
  })
}

export function putUiPage(data: UiPageUpdate) {
  return put<UiPageSaved>({
    url: '/ui/page',
    data: () => {
      return data
    },
  })
}

export function deleteUiPage(id: number | string | Array<number | string>) {
  return deleted<null>({
    url: '/ui/page',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function getUiPageName(moduleId: number | string | null, projectProductId?: number | string) {
  return get<ApiOption[]>({
    url: '/ui/page/name',
    data: () => {
      return {
        module_id: moduleId,
        project_product_id: projectProductId ?? undefined,
      }
    },
  }).then(readApiOptionResponse)
}
