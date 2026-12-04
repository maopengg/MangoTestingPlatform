import { deleted, get, post, put } from '@/api/http'
import type {
  UiCaseBatchResult, UiCaseCreate, UiCaseExecution, UiCasePublicationStatus, UiCaseQuery,
  UiCaseRecord, UiCaseSaved, UiCaseUpdate,
} from './case-types'

export function getUiCase(data: UiCaseQuery) {
  return get<UiCaseRecord[]>({
    url: '/ui/case',
    data: () => {
      return data
    },
  })
}

export function postUiCase(data: UiCaseCreate) {
  return post<UiCaseSaved>({
    url: '/ui/case',
    data: () => {
      return data
    },
  })
}

export function putUiCase(data: UiCaseUpdate) {
  return put<UiCaseSaved>({
    url: '/ui/case',
    data: () => {
      return data
    },
  })
}

export function putUiCasePublication(caseId: number | string, targetStatus: UiCasePublicationStatus) {
  return put<{ id: number; publication_status: UiCasePublicationStatus }>({
    url: '/ui/case/publication',
    data: () => ({
      case_id: caseId,
      target_status: targetStatus,
    }),
  })
}

export function deleteUiCase(id: number | string | Array<string | number>) {
  return deleted<null>({
    url: '/ui/case',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function postUiCaseCopy(caseId: number | string) {
  return post<UiCaseSaved>({
    url: '/ui/case/copy',
    data: () => {
      return {
        case_id: caseId,
      }
    },
  })
}

export function postUiRunCaseBatch(caseIdList: Array<number | string>, testingEnvironment: number | string) {
  return post<UiCaseBatchResult>({
    url: 'ui/case/batch',
    data: () => {
      return {
        case_id_list: caseIdList,
        test_env: testingEnvironment,
      }
    },
  })
}

export function getUiCaseRun(caseId: number | string, testingEnvironment: number | string, actuatorUsername?: string) {
  return get<UiCaseExecution>({
    url: '/ui/case/test',
    data: () => {
      const params: { case_id: number | string; test_env: number | string; actuator_username?: string } = {
        case_id: caseId,
        test_env: testingEnvironment,
      }
      if (actuatorUsername) params.actuator_username = actuatorUsername
      return params
    },
  })
}
