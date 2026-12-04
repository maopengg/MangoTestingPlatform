import { deleted, get, post, put } from '@/api/http'
import type { UiStepConditionGroup } from '@/types/uitest/case'
import type { UserReference } from '@/api/user/profile-types'
import type { UiElementSaved } from './element-types'
import type { UiPageStepFlow } from './page-step-types'

type StepId = number | string
type StepConditions = UiStepConditionGroup | Record<string, never>

export interface UiPageStepDetailFields {
  type: number
  ele_name: StepId | null
  step_sort: number
  ope_key: string | null
  ope_value: unknown
  sql_execute: unknown
  key_list: unknown
  sql: string | null
  custom: unknown
  key: string | null
  value: string | null
  condition_value: unknown
  func: string | null
  precondition: StepConditions
  postcondition: StepConditions
}

interface UiPageStepDetailSaved extends UiPageStepDetailFields {
  id: number
  page_step: number
  ele_name: number | null
  update_user: number | null
  create_time: string
  update_time: string
}

interface UiPageStepDetailRecord extends Omit<UiPageStepDetailSaved, 'ele_name' | 'update_user'> {
  ele_name: UiElementSaved | null
  update_user: UserReference | null
}

export type UiPageStepsDetailPayload = Partial<UiPageStepDetailFields> & {
  id?: StepId
  page_step: StepId
  page_type?: number
  flow_data?: UiPageStepFlow
  node_id?: string
}

interface UiPageStepDetailFlowSaved extends UiPageStepDetailSaved {
  page_step_detail_id: number
  page_step_id: number
  flow_data: UiPageStepFlow | Record<string, never>
  run_flow: string | null
}

export function getUiPageStepsDetailed(id: number | string) {
  return get<UiPageStepDetailRecord[]>({
    url: '/ui/page/steps/detailed',
    data: () => {
      return {
        page_step_id: id,
      }
    },
  })
}

export function getUiPageStepsDetailedById(id: number | string) {
  return get<UiPageStepDetailRecord[]>({
    url: '/ui/page/steps/detailed',
    data: () => {
      return {
        id,
      }
    },
  })
}

export function postUiPageStepsDetailed(data: UiPageStepsDetailPayload, parent_id: number | string) {
  return post<UiPageStepDetailFlowSaved>({
    url: '/ui/page/steps/detailed',
    data: () => {
      return { ...data, parent_id }
    },
  })
}

export function postUiPageStepNodeCopy(data: {
  page_step_id: number | string
  source_detail_id: number | string
  node_id: string
  flow_data: UiPageStepFlow
}) {
  return post<UiPageStepDetailFlowSaved>({
    url: '/ui/page/steps/detailed/copy',
    data: () => data,
  })
}

export function putUiPageStepsDetailed(data: UiPageStepsDetailPayload & { id: StepId }, parent_id: number | string) {
  return put<UiPageStepDetailSaved>({
    url: '/ui/page/steps/detailed',
    data: () => {
      return { ...data, parent_id }
    },
  })
}

export function deleteUiPageStepsDetailed(id: number | string | Array<number | string>, parentId: number | string) {
  return deleted<{ detail_count: number; node_count: number }>({
    url: '/ui/page/steps/detailed',
    data: () => {
      return {
        id: id,
        parent_id: parentId,
      }
    },
  })
}

export function putUiPagePutStepSort(data: Array<{ id: number | string; step_sort: number }>) {
  return put<null>({
    url: '/ui/page/steps/detailed/sort',
    data: () => {
      return {
        step_sort_list: data,
      }
    },
  })
}
