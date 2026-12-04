import { deleted, get, post, put } from '@/api/http'
import type { UserReference } from '@/api/user/profile-types'
import type { UiCaseSaved } from './case-types'
import type { UiPageStepRecord } from './page-step-types'

type CaseStepId = number | string

interface UiCaseStepFields {
  case: CaseStepId
  page_step: CaseStepId
  case_sort: number
  case_data?: unknown[] | null
  switch_step_open_url?: number
  error_retry?: number | null
  status?: number
  error_message?: string | null
}

type UiCaseStepCreate = UiCaseStepFields & {
  module?: CaseStepId
  page?: CaseStepId
  case_cache_data?: unknown[]
  case_cache_ass?: unknown[]
}
type UiCaseStepUpdate = Partial<UiCaseStepFields> & { id: CaseStepId }

interface UiCaseStepSaved extends Required<UiCaseStepFields> {
  id: number
  case: number
  page_step: number
  update_user: number | null
  create_time: string
  update_time: string
}

interface UiCaseStepRecord extends Omit<UiCaseStepSaved, 'case' | 'page_step' | 'update_user'> {
  case: UiCaseSaved
  page_step: UiPageStepRecord
  update_user: UserReference | null
}

interface UiCaseStepRefreshResult {
  updated: Array<{
    case_step_id: number
    case_data_count: number
    added_count: number
    updated_count: number
    unchanged_count: number
    removed_count: number
    initialized_count: number
  }>
}

export function getUiCaseStepsDetailed(caseId: number | string) {
  return get<UiCaseStepRecord[]>({
    url: '/ui/case/steps/detailed',
    data: () => {
      return {
        case_id: caseId,
      }
    },
  })
}

export function postUiCaseStepsDetailed(data: UiCaseStepCreate, parent_id: number | string) {
  return post<UiCaseStepSaved>({
    url: '/ui/case/steps/detailed',
    data: () => {
      return { ...data, parent_id }
    },
  })
}

export function putUiCaseStepsDetailed(data: UiCaseStepUpdate, parent_id: number | string) {
  return put<UiCaseStepSaved>({
    url: '/ui/case/steps/detailed',
    data: () => {
      return { ...data, parent_id }
    },
  })
}

export function deleteUiCaseStepsDetailed(id: number | string | string[] | number[], parentId: number | string) {
  return deleted<null>({
    url: '/ui/case/steps/detailed',
    data: () => {
      return {
        id: id,
        parent_id: parentId,
      }
    },
  })
}

export function getUiCaseStepsRefreshCacheData(id: number | string, case_id: number | string | null = null) {
  return get<UiCaseStepRefreshResult>({
    url: '/ui/case/steps/detailed/refresh',
    data: () => {
      return {
        id: id,
        case_id: case_id,
      }
    },
  })
}

export function putUiCasePutCaseSort(caseSortList: Array<{ id: number | string; case_sort: number }>) {
  return put<null>({
    url: '/ui/case/steps/detailed/sort',
    data: () => {
      return {
        case_sort_list: caseSortList,
      }
    },
  })
}
