import { type ProjectApiOption, type ApiOption, readProjectOptionResponse, readApiOptionResponse } from '@/api/option-response'
import { deleted, get, post, put, type Response } from '@/api/http'
import type { ProductCatalogCreate, ProductCatalogQuery, ProductCatalogRecord, ProductCatalogSaved, ProductCatalogUpdate } from './catalog-types'

export function getUserProductAllModuleName(projectId: number | string | null): Promise<Response<ApiOption[]>> {
  return get<ApiOption[]>({
    url: '/system/product/all/module/name',
    data: () => {
      return {
        project_id: projectId,
      }
    },
  })
}

export function getUserProductName(projectId: number | null = null): Promise<Response<ApiOption[]>> {
  return get<ApiOption[]>({
    url: '/system/product/name',
    data: () => {
      return {
        project_id: projectId,
      }
    },
  }).then(readApiOptionResponse)
}

export function getProductProjectOptions(): Promise<Response<ProjectApiOption[]>> {
  return get<ProjectApiOption[]>({
    url: '/system/product/project-options',
    data: () => {
      return {}
    },
  }).then(readProjectOptionResponse)
}

export function getUserProduct(data: ProductCatalogQuery): Promise<Response<ProductCatalogRecord[]>> {
  return get<ProductCatalogRecord[]>({
    url: '/system/product',
    data: () => {
      return data
    },
  })
}

export function postUserProduct(data: ProductCatalogCreate): Promise<Response<ProductCatalogSaved>> {
  return post<ProductCatalogSaved>({
    url: '/system/product',
    data: () => {
      return data
    },
  })
}

export function putUserProduct(data: ProductCatalogUpdate): Promise<Response<ProductCatalogSaved>> {
  return put<ProductCatalogSaved>({
    url: '/system/product',
    data: () => {
      return data
    },
  })
}

export function deleteUserProduct(id: number | string | string[] | number[]): Promise<Response<null>> {
  return deleted<null>({
    url: '/system/product',
    data: () => {
      return {
        id: id,
      }
    },
  })
}
