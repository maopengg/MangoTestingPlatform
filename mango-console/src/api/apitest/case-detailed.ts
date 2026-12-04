import { deleted, get, post, put } from '@/api/http'
import type { ApiCaseDetailedPayload, ApiCaseStepRecord, ApiCaseStepSaved, ApiCaseStepConfigSaved } from './case-types'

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

export function deleteApiCaseDetailed(id: number | string[] | number[], parentId?: number | string) {
  const data: { id: typeof id; parent_id?: number | string } = {
    id: id,
  }
  if (parentId) {
    data['parent_id'] = parentId
  }
  return deleted<null>({
    url: '/api/case/detailed',
    data: () => {
      return data
    },
  })
}

export function putApiPutCaseSort(data: Array<{ id: number | string; case_sort: number }>) {
  return put<null>({
    url: '/api/case/detailed/sort',
    data: () => {
      return {
        case_sort_list: data,
      }
    },
  })
}

export function putApiPutRefreshApiInfo(id: number) {
  return put<null>({
    url: '/api/case/detailed/refresh',
    data: () => {
      return {
        id: id,
      }
    },
  })
}
