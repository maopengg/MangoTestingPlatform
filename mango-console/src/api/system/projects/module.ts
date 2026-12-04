import { deleted, get, post, put, type Response } from '@/api/http'
import { readModuleNames, readModuleTree, invalidateModuleDirectoryCache } from '@/api/system/projects/module-directory-cache'
import { readApiOptionResponse } from '@/api/option-response'
import type {
  ModuleCreate, ModuleListQuery, ModuleListRecord, ModuleNameOption, ModulePathCreate,
  ModuleSavedRecord, ModuleTreeNode, ModuleUpdate,
} from './module-types'

function moduleChanged<T>(response: Response<T>): Response<T> {
  if (response.code === 200) invalidateModuleDirectoryCache()
  return response
}

export function getUserModule(data: ModuleListQuery): Promise<Response<ModuleListRecord[]>> {
  return get<ModuleListRecord[]>({
    url: '/system/module',
    data: () => {
      return data
    },
  })
}

export function postUserModule(data: ModuleCreate): Promise<Response<ModuleSavedRecord>> {
  return post<ModuleSavedRecord>({
    url: '/system/module',
    data: () => {
      return data
    },
  }).then(moduleChanged)
}

export function postUserModulePath(data: ModulePathCreate): Promise<Response<ModuleSavedRecord>> {
  return post<ModuleSavedRecord>({
    url: '/system/module/path',
    data: () => data,
  }).then(moduleChanged)
}

export function putUserModule(data: ModuleUpdate): Promise<Response<ModuleSavedRecord>> {
  return put<ModuleSavedRecord>({
    url: '/system/module',
    data: () => {
      return data
    },
  }).then(moduleChanged)
}

export function deleteUserModule(id: number | string[] | number[]): Promise<Response<null>> {
  return deleted<null>({
    url: '/system/module',
    data: () => {
      return {
        id: id,
      }
    },
  }).then(moduleChanged)
}

export function getUserModuleName(projectProductId: number | string | (number | string)[], force = false): Promise<Response<ModuleNameOption[]>> {
  const resolvedId = Array.isArray(projectProductId) ? projectProductId[projectProductId.length - 1] ?? null : projectProductId
  return readModuleNames(resolvedId, () => get<ModuleNameOption[]>({
    url: '/system/module/name',
    data: () => {
      return {
        project_product_id: resolvedId,
      }
    },
  }).then(readApiOptionResponse), force)
}

export function getUserModuleTree(projectProductId?: number | string | (number | string)[], force = false): Promise<Response<ModuleTreeNode[]>> {
  const resolvedId = Array.isArray(projectProductId) ? projectProductId[projectProductId.length - 1] ?? null : projectProductId
  return readModuleTree(resolvedId, () => get<ModuleTreeNode[]>({
    url: '/system/module/tree',
    data: () =>
      resolvedId === null || resolvedId === undefined
        ? {}
        : { project_product_id: resolvedId },
  }).then(readApiOptionResponse), force)
}
