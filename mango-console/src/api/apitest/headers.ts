import { deleted, get, post, put, type Response } from '@/api/http'
import type {
  ApiConfigurationReferenceCase, ApiHeaderCreate, ApiHeaderId, ApiHeaderQuery,
  ApiHeaderRow, ApiHeaderSaved, ApiHeaderUpdate,
} from './header-types'

export function getApiHeaderReferenceCounts(ids: ApiHeaderId[]): Promise<Response<Record<string, number>>> {
  return get<Record<string, number>>({ url: '/api/headers/reference-counts', data: () => ({ ids: ids.join(',') }) })
}
export function getApiHeaderReferenceCases(id: ApiHeaderId, page = 1, pageSize = 20): Promise<Response<ApiConfigurationReferenceCase[]>> {
  return get<ApiConfigurationReferenceCase[]>({ url: '/api/headers/reference-cases', data: () => ({ id, page, pageSize }) })
}

export function getApiHeaders(data: ApiHeaderQuery): Promise<Response<ApiHeaderRow[]>> {
  return get<ApiHeaderRow[]>({
    url: '/api/headers',
    data: () => {
      return data
    },
  })
}

export function postApiHeaders(data: ApiHeaderCreate): Promise<Response<ApiHeaderSaved>> {
  return post<ApiHeaderSaved>({
    url: '/api/headers',
    data: () => {
      return data
    },
  })
}

export function putApiHeaders(data: ApiHeaderUpdate): Promise<Response<ApiHeaderSaved>> {
  return put<ApiHeaderSaved>({ url: '/api/headers',
    data: () => {
      return data
    },
  })
}

export function deleteApiHeaders(id: number | string[] | number[]): Promise<Response<null>> {
  return deleted<null>({
    url: '/api/headers',
    data: () => {
      return {
        id: id,
      }
    },
  })
}
