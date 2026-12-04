import { deleted, get, post, put, type Response } from '@/api/http'
import type { ApiConfigurationReferenceCase } from './header-types'
import type {
  ApiPublicCreate, ApiPublicQuery, ApiPublicRecord, ApiPublicSaved, ApiPublicTagSummary,
  ApiPublicTagUpdate, ApiPublicUpdate,
} from './public-types'

export function getApiPublicReferenceCounts(ids: Array<string | number>) {
  return get<Record<string, number>>({ url: '/api/public/reference-counts', data: () => ({ ids: ids.join(',') }) })
}
export function getApiPublicReferenceCases(id: string | number, page = 1, pageSize = 20) {
  return get<ApiConfigurationReferenceCase[]>({ url: '/api/public/reference-cases', data: () => ({ id, page, pageSize }) })
}

export function getApiPublic(data: ApiPublicQuery & { tag_summary: true }): Promise<Response<ApiPublicTagSummary>>
export function getApiPublic(data: ApiPublicQuery): Promise<Response<ApiPublicRecord[]>>
export function getApiPublic(data: ApiPublicQuery) {
  return get<ApiPublicRecord[] | ApiPublicTagSummary>({
    url: '/api/public',
    data: () => {
      return data
    },
  })
}

export function postApiPublic(data: ApiPublicCreate) {
  return post<ApiPublicSaved>({
    url: '/api/public',
    data: () => {
      return data
    },
  })
}

export function putApiPublic(data: ApiPublicTagUpdate): Promise<Response<{ count: number }>>
export function putApiPublic(data: ApiPublicUpdate): Promise<Response<ApiPublicSaved>>
export function putApiPublic(data: ApiPublicUpdate | ApiPublicTagUpdate) {
  return put<ApiPublicSaved | { count: number }>({ url: '/api/public',
    data: () => {
      return data
    },
  })
}

export function deleteApiPublic(id: number | string[] | number[]) {
  return deleted<null>({
    url: '/api/public',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function putApiPublicPutStatus(id: number, status: number) {
  return put<null>({
    url: '/api/public/status',
    data: () => {
      return {
        id: id,
        status: status,
      }
    },
  })
}
