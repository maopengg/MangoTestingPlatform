import { deleted, get, post, put } from '@/api/http'
import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { UserReference } from '@/api/user/profile-types'

type FileId = number | string

export interface TestFileQuery {
  id?: FileId
  id__in?: string
  name?: string
  project_product?: FileId
  update_user?: FileId
  update_user__in?: string
  type?: number
  page?: number
  pageSize?: number
}

export interface TestFileUpdate {
  id: FileId
  project_product?: FileId | null
  name?: string
  allow_download?: boolean
}

export interface TestFileSaved {
  id: number
  user: number | null
  update_user: number | null
  project_product: number | null
  type: number
  name: string
  test_file: string | null
  failed_screenshot: string | null
  file_size: number | string
  file_size_display: string
  allow_download: boolean
  create_time: string
  update_time: string
}

export interface TestFileListRecord extends Omit<TestFileSaved, 'user' | 'update_user' | 'project_product'> {
  user: UserReference | null
  update_user: UserReference | null
  project_product: ProductCatalogRecord | null
}

export function getUserFile(value: TestFileQuery) {
  return get<TestFileListRecord[]>({
    url: '/system/file',
    data: () => {
      return value
    },
  })
}

export function postUserFile(data: FormData) {
  return post<TestFileSaved | string>({
    url: '/system/file',
    headers: {
      'Content-Type': 'multipart/form-data',
    },
    data: () => {
      return data
    },
  })
}

export function putUserFile(data: TestFileUpdate) {
  return put<TestFileSaved>({
    url: '/system/file',
    data: () => {
      return data
    },
  })
}

export function deleteUserFile(id: number | string[] | number[]) {
  return deleted<null>({
    url: '/system/file',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function getUserFileDownloadUrl(id: number | string) {
  return get<string>({
    url: '/system/file/download/url',
    data: () => {
      return {
        id,
      }
    },
  })
}

export function getExecutionArtifactDownloadUrl(path: string) {
  return get<string>({
    url: '/system/file/artifact/download/url',
    data: () => ({ path }),
  })
}
