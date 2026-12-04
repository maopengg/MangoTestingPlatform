import { deleted, get, post } from '@/api/http'
import type { ApiInfoRelease, ApiInfoRevisionDetail, ApiInfoRevisionListItem } from '@/types/apitest/info-version'

export function getApiInfoRevisionList(apiInfoId: number | string) {
  return get<ApiInfoRevisionListItem[]>({ url: '/api/info/revision', data: () => ({ api_info_id: apiInfoId }) })
}

export function getApiInfoRevisionDetail(revisionId: number) {
  return get<ApiInfoRevisionDetail>({
    url: '/api/info/revision/detail',
    losslessJson: true,
    data: () => ({ id: revisionId }),
  })
}

export function createApiInfoRevision(apiInfoId: number | string, summary?: string) {
  return post<ApiInfoRevisionListItem>({
    url: '/api/info/revision',
    data: () => ({ api_info_id: Number(apiInfoId), summary }),
  })
}

export function publishApiInfoRevision(
  apiInfoId: number | string,
  revisionId: number,
  releaseNote?: string
) {
  return post<ApiInfoRelease>({
    url: '/api/info/release',
    data: () => ({
      api_info_id: Number(apiInfoId),
      revision_id: revisionId,
      release_note: releaseNote,
    }),
  })
}

export function checkoutApiInfoRevision(
  apiInfoId: number | string,
  revisionId: number,
  summary?: string
) {
  return post<{ api_info_id: number }>({
    url: '/api/info/revision/checkout',
    data: () => ({ api_info_id: Number(apiInfoId), revision_id: revisionId, summary }),
  })
}

export function deleteApiInfoRevision(apiInfoId: number | string, revisionId: number) {
  return deleted<{ revision_id: number; revision_no: number }>({
    url: '/api/info/revision',
    data: () => ({ api_info_id: Number(apiInfoId), revision_id: revisionId }),
  })
}
