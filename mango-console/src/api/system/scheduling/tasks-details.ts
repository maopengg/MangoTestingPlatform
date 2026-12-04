import { readApiOptionResponse } from '@/api/option-response'
import { deleted, get, post, put } from '@/api/http'

import type {
  ScheduledCaseBindingResult, ScheduledCaseCreate, ScheduledCaseIdRow, ScheduledCaseOption,
  ScheduledCaseOptionFilters, ScheduledCaseQuery, ScheduledCaseRow, ScheduledCaseSaved, ScheduledCaseUpdate,
} from './task-case-types'

export function getSystemTasksRunCase(data: ScheduledCaseQuery) {
  return get<Array<ScheduledCaseRow | ScheduledCaseIdRow>>({
    url: 'system/tasks/details',
    data: () => {
      return data
    },
  })
}

export function postSystemTasksRunCase(data: ScheduledCaseCreate) {
  return post<ScheduledCaseBindingResult>({
    url: 'system/tasks/details',
    data: () => {
      return data
    },
  })
}

export function putSystemTasksRunCase(data: ScheduledCaseUpdate) {
  return put<ScheduledCaseSaved>({
    url: 'system/tasks/details',
    data: () => {
      return data
    },
  })
}

export function deleteSystemTasksRunCase(id: number | string | string[] | number[]) {
  return deleted<null>({
    url: 'system/tasks/details',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function postSystemTasksBatchSetCases(
  caseIdList: Array<string | number>,
  scheduledTasksId: string | number,
  type: number
) {
  return post<ScheduledCaseBindingResult>({
    url: 'system/tasks/details/batch/set/cases',
    data: () => {
      return {
        case_id_list: caseIdList,
        scheduled_tasks_id: scheduledTasksId,
        type: type,
      }
    },
  })
}

export function postSystemTasksBatchSetCaseVersions(
  caseItems: Array<{ case_id: number; case_release_id: number }>,
  scheduledTasksId: string | number,
  type: number
) {
  return post<ScheduledCaseBindingResult>({
    url: 'system/tasks/details/batch/set/cases',
    data: () => ({
      case_items: caseItems,
      scheduled_tasks_id: scheduledTasksId,
      type,
    }),
  })
}

export function getSystemTasksTypeCaseName(
  type: number,
  moduleId?: number | string,
  projectProductId?: number | string | null,
  moduleIds?: Array<number | string>,
  filters: ScheduledCaseOptionFilters = {},
  taskId?: number | string
) {
  return get<ScheduledCaseOption[]>({
    url: 'system/tasks/details/type/case/name',
    data: () => {
      return {
        type: type,
        module_id: moduleId,
        project_product_id: projectProductId,
        module_ids: moduleIds?.join(','),
        task_id: taskId,
        ...filters,
      }
    },
  }).then(readApiOptionResponse)
}
