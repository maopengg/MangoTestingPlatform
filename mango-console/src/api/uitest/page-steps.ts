import { type ApiOption, readApiOptionResponse } from '@/api/option-response'
import { deleted, get, post, put } from '@/api/http'
import type { UiDebugPageStepExecution, UiStepDebugControl } from './execution-types'
import type {
  UiPageStepAssetModule, UiPageStepAssetOption, UiPageStepAssetProject, UiPageStepCreate,
  UiPageStepFlow, UiPageStepHealDetail, UiPageStepHealPage, UiPageStepHealRecord, UiPageStepQuery,
  UiPageStepRecord, UiPageStepRecordingResult, UiPageStepReferenceCase, UiPageStepRollbackResult,
  UiPageStepSaved, UiPageStepUpdate, UiPageStepVersion,
} from './page-step-types'

export function getUiSteps(data: UiPageStepQuery, silentError = false) {
  return get<UiPageStepRecord[]>({
    url: '/ui/page/steps',
    silentError,
    data: () => {
      return data
    },
  })
}

export function getUiPageStepReferencedCases(pageStepId: number | string) {
  return get<UiPageStepReferenceCase[]>({
    url: '/ui/page/steps/cases',
    data: () => ({
      page_step_id: pageStepId,
    }),
  })
}

export function deleteUiSteps(id: number | string | Array<number | string>) {
  return deleted<null>({
    url: '/ui/page/steps',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function postUiSteps(data: UiPageStepCreate) {
  return post<UiPageStepSaved>({
    url: '/ui/page/steps',
    data: () => {
      return data
    },
  })
}

export function postUiPageStepRecordingCommit(data: {
  page_id: number | string
  name: string
  nodes: Record<string, unknown>[]
}) {
  return post<UiPageStepRecordingResult>({
    url: '/ui/page/steps/recording/commit',
    data: () => data,
  })
}

export function putUiSteps(data: UiPageStepUpdate) {
  return put<UiPageStepSaved>({
    url: '/ui/page/steps',
    data: () => {
      return data
    },
  })
}

export function getUiStepsTest(
  id: number | string,
  testObj: number | string,
  workspaceId?: string,
  control: Partial<UiStepDebugControl> = {},
  pageStepDetailId?: number | string,
  silentError = false
) {
  const validDetailId = typeof pageStepDetailId === 'number'
    ? Number.isSafeInteger(pageStepDetailId) && pageStepDetailId >= 0
    : typeof pageStepDetailId === 'string' && /^\d+$/.test(pageStepDetailId)
  return get<UiDebugPageStepExecution>({
    url: '/ui/page/steps/test',
    data: () => {
      return {
        page_step_id: id,
        te: testObj,
        workspace_id: workspaceId || undefined,
        page_step_detail_id:
          validDetailId ? pageStepDetailId : undefined,
        ...control,
      }
    },
    silentError,
  })
}

export function postUiPageStepOpenBrowser(data: {
  page_step_id: number | string
  test_env: number | string
}) {
  return post<UiDebugPageStepExecution>({
    url: '/ui/page/steps/browser/open',
    data: () => data,
  })
}

export function getUiStepsPageStepsName(pageId: number) {
  return get<ApiOption[]>({
    url: '/ui/page/steps/name',
    data: () => {
      return {
        page_id: pageId,
      }
    },
  }).then(readApiOptionResponse)
}

export function getUiPageStepAssetProducts() {
  return get<UiPageStepAssetProject[]>({
    url: '/ui/page/steps/asset/products',
    data: () => {
      return {}
    },
  })
}

export function getUiPageStepAssetModules(projectProductId: number | string) {
  return get<UiPageStepAssetModule[]>({
    url: '/ui/page/steps/asset/modules',
    data: () => {
      return {
        project_product_id: projectProductId,
      }
    },
  })
}

export function getUiPageStepAssetSteps(
  projectProductId: number | string,
  moduleId: number | string
) {
  return get<UiPageStepAssetOption[]>({
    url: '/ui/page/steps/asset/steps',
    data: () => ({
      project_product_id: projectProductId,
      module_id: moduleId,
    }),
  })
}

export function getUiPageStepsCopy(pageId: number) {
  return post<UiPageStepSaved>({
    url: '/ui/page/steps/copy',
    data: () => {
      return {
        page_id: pageId,
      }
    },
  })
}

export function getUiPageStepHealRecords(pageStepId: number | string, page = 1, pageSize = 20) {
  return get<UiPageStepHealPage>({
    url: '/ui/page/steps/healing/records',
    data: () => ({ page_step_id: pageStepId, page, page_size: pageSize }),
  })
}

export function getUiPageStepHealRecord(recordId: number | string) {
  return get<UiPageStepHealDetail>({
    url: '/ui/page/steps/healing/record',
    data: () => ({ record_id: recordId }),
  })
}

export function postUiPageStepHealApply(recordId: number | string, reviewedFlowData?: UiPageStepFlow) {
  return post<UiPageStepHealRecord>({
    url: '/ui/page/steps/healing/apply',
    data: () => ({ record_id: recordId, reviewed_flow_data: reviewedFlowData }),
  })
}

export function postUiPageStepHealReject(recordId: number | string) {
  return post<UiPageStepHealRecord>({
    url: '/ui/page/steps/healing/reject',
    data: () => ({ record_id: recordId }),
  })
}

export function getUiPageStepVersions(pageStepId: number | string) {
  return get<UiPageStepVersion[]>({
    url: '/ui/page/steps/healing/versions',
    data: () => ({ page_step_id: pageStepId }),
  })
}

export function postUiPageStepRollback(pageStepId: number | string, version: number) {
  return post<UiPageStepRollbackResult>({
    url: '/ui/page/steps/healing/rollback',
    data: () => ({ page_step_id: pageStepId, version }),
  })
}
