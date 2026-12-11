import { deleted, get, post } from '@/api/http'
import type { ApiInfoVersionDetail, ApiInfoVersionRow } from './info-version-types'

export function getApiInfoVersionList(apiInfoId: number | string) {
  return get<ApiInfoVersionRow[]>({ url: '/api/info/release', data: () => ({ api_info_id: apiInfoId }) })
}

export function getApiInfoVersionDetail(releaseId: number) {
  return get<ApiInfoVersionDetail>({
    url: '/api/info/release/detail', losslessJson: true, data: () => ({ id: releaseId }),
  })
}

export function createApiInfoVersion(apiInfoId: number | string) {
  return post<ApiInfoVersionRow>({
    url: '/api/info/release/freeze', data: () => ({ api_info_id: apiInfoId }),
  })
}

export function publishApiInfoVersion(apiInfoId: number | string, releaseId: number) {
  return post<ApiInfoVersionRow>({
    url: '/api/info/release', data: () => ({ api_info_id: apiInfoId, release_id: releaseId }),
  })
}

export function checkoutApiInfoVersion(apiInfoId: number | string, releaseId: number) {
  return post<{ api_info_id: number }>({
    url: '/api/info/release/checkout', data: () => ({ api_info_id: apiInfoId, release_id: releaseId }),
  })
}

export function deleteApiInfoVersion(apiInfoId: number | string, releaseId: number) {
  return deleted<{ release_id: number }>({
    url: '/api/info/release', data: () => ({ api_info_id: apiInfoId, release_id: releaseId }),
  })
}
