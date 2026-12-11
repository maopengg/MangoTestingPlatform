import { deleted, get, post, put } from '@/api/http'
import type { ApiCaseDraftWrite, ApiCaseDraftWriteResult, ApiCaseDetailedPayload, ApiCaseStepRecord, ApiCaseStepSaved, ApiCaseStepConfigSaved } from './case-types'

export function getApiCaseDetailed(caseId: number | string) {
  return get<ApiCaseStepRecord[]>({
    url: '/api/case/detailed',
    losslessJson: true,
    data: () => {
      return {
        case_id: caseId,
      }
    },
  })
}

export function postApiCaseDetailed(data: ApiCaseDetailedPayload, parent_id: number | string) {
  return post<ApiCaseStepSaved>({
    url: '/api/case/detailed',
    losslessJson: true,
    data: () => {
      return { ...data, parent_id }
    },
  })
}

export function putApiCaseDetailed(data: ApiCaseDetailedPayload, parent_id: number | string) {
  return put<ApiCaseStepSaved | ApiCaseStepConfigSaved>({
    url: '/api/case/detailed',
    losslessJson: true,
    data: () => {
      return { ...data, parent_id }
    },
  })
}

export function deleteApiCaseDetailed(id: number | string, draft: ApiCaseDraftWrite) {
  return deleted<ApiCaseDraftWriteResult>({
    url: '/api/case/detailed',
    data: () => {
      return { id, ...draft }
    },
  })
}

export function putApiPutCaseSort(data: Array<{ id: number | string; case_sort: number }>,
                                  caseId: number | string, draft: ApiCaseDraftWrite) {
  return put<ApiCaseDraftWriteResult>({
    url: '/api/case/detailed/sort',
    data: () => {
      return {
        case_sort_list: data,
        case_id: caseId,
        ...draft,
      }
    },
  })
}

export function putApiPutRefreshApiInfo(id: number, draft: ApiCaseDraftWrite) {
  return put<ApiCaseDraftWriteResult>({
    url: '/api/case/detailed/refresh',
    data: () => {
      return {
        id: id,
        ...draft,
      }
    },
  })
}
