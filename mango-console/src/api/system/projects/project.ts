import { type ApiOption, type ProjectApiOption, readProjectOptionResponse } from '@/api/option-response'
import { deleted, get, post, put, type Response } from '@/api/http'
import type { ProjectCatalogQuery, ProjectCatalogRecord } from './catalog-types'

type ProjectProductDirectory = ApiOption & {
  children: Array<ApiOption & { description: string }>
}

type ProjectPytestDirectory = ApiOption & {
  children: Array<ApiOption & { project_product_id: number; children: ApiOption[] }>
}

type ProjectEnvironmentDirectory = ApiOption & { children: ApiOption[] }

export function getUserDepartmentList(data: ProjectCatalogQuery): Promise<Response<ProjectCatalogRecord[]>> {
  return get<ProjectCatalogRecord[]>({
    url: '/system/project',
    data: () => {
      return data
    },
  })
}

export function postUserDepartmentList(data: { name: string; status?: number }): Promise<Response<ProjectCatalogRecord>> {
  return post<ProjectCatalogRecord>({
    url: '/system/project',
    data: () => {
      return data
    },
  })
}

export function putUserDepartmentList(data: { id: number | string; name?: string; status?: number }): Promise<Response<ProjectCatalogRecord>> {
  return put<ProjectCatalogRecord>({ url: '/system/project',
    data: () => {
      return data
    },
  })
}

export function deleteUserDepartmentList(id: number | string[] | number[]): Promise<Response<null>> {
  return deleted<null>({
    url: '/system/project',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function getUserProjectAll(): Promise<Response<ProjectApiOption[]>> {
  return get<ProjectApiOption[]>({
    url: '/system/project/all',
    data: () => {
      return {}
    },
  }).then(readProjectOptionResponse)
}

export function getUserProjectProductName(): Promise<Response<ProjectProductDirectory[]>> {
  return get<ProjectProductDirectory[]>({
    url: '/system/project/product/name',
    data: () => {
      return {}
    },
  })
}

export function getUserTestObjName(): Promise<Response<ProjectEnvironmentDirectory[]>> {
  return get<ProjectEnvironmentDirectory[]>({
    url: '/system/project/environment/name',
    data: () => {
      return {}
    },
  })
}

export function getProjectPytestName(): Promise<Response<ProjectPytestDirectory[]>> {
  return get<ProjectPytestDirectory[]>({
    url: '/system/project/pytest/name',
    data: () => {
      return {}
    },
  })
}
