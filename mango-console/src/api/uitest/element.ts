import { deleted, get, post, put } from '@/api/http'
import type { UiDebugPageStepExecution } from './execution-types'
import type {
  UiElementAiHistoryQuery, UiElementAiInfo, UiElementAiQuery, UiElementHealDetail, UiElementHealQuery,
  UiElementHealRecord, UiElementHistoryPage, UiElementLocatorRecommendation,
  UiElementLocatorRecommendationRequest, UiElementSnapshot, UiElementSnapshotDetail,
  UiElementSnapshotQuery, UiElementSnapshotRequest,
} from './element-ai-types'
import type {
  UiElementCategoryQuery, UiElementCategoryRecord, UiElementCreate, UiElementIdentityQuery,
  UiElementIdentityResult, UiElementNameRecord, UiElementQuery, UiElementRecord, UiElementSaved,
  UiElementUpdate,
  UiElementAiState, UiElementCheckRequest, UiElementCheckResult, UiElementScanMode, UiElementScanResult,
} from './element-types'

export function getUiElement(data: UiElementQuery) {
  return get<UiElementRecord[]>({
    url: '/ui/element',
    data: () => {
      return data
    },
  })
}

export function getUiElementCategory(data: UiElementCategoryQuery) {
  return get<UiElementCategoryRecord[]>({
    url: '/ui/element/category',
    data: () => {
      return data
    },
  })
}

export function getUiElementIdentity(data: UiElementIdentityQuery) {
  return get<UiElementIdentityResult>({
    url: '/ui/element/identity',
    data: () => data,
  })
}

export function getUiElementAiInfo(data: UiElementAiQuery) {
  return get<UiElementAiInfo>({
    url: '/ui/element/ai/info',
    data: () => {
      return data
    },
  })
}

export function getUiElementAiSnapshots(data: UiElementAiHistoryQuery) {
  return get<UiElementHistoryPage<UiElementSnapshot>>({
    url: '/ui/element/ai/snapshots',
    data: () => data,
  })
}

export function getUiElementAiSnapshotDetail(data: UiElementSnapshotQuery) {
  return get<UiElementSnapshotDetail>({
    url: '/ui/element/ai/snapshot/detail',
    data: () => data,
  })
}

export function getUiElementAiHealRecords(data: UiElementAiHistoryQuery) {
  return get<UiElementHistoryPage<UiElementHealRecord>>({
    url: '/ui/element/ai/heal-records',
    data: () => data,
  })
}

export function getUiElementAiHealRecordDetail(data: UiElementHealQuery) {
  return get<UiElementHealDetail>({
    url: '/ui/element/ai/heal-record/detail',
    data: () => data,
  })
}

export function putUiElementAiHealApply(data: {
  record_id: number | string
  candidate_index?: number
  target_slot?: number
}) {
  return put<UiElementAiState>({
    url: '/ui/element/ai/heal-record/apply',
    data: () => {
      return data
    },
  })
}

export function postUiElementAiSnapshot(data: UiElementSnapshotRequest) {
  return post<{ id: number; reused: boolean }>({
    url: '/ui/element/ai/snapshot',
    data: () => {
      return data
    },
  })
}

export function postUiElementAiLocatorRecommend(data: UiElementLocatorRecommendationRequest) {
  return post<UiElementLocatorRecommendation>({
    url: '/ui/element/ai/locator/recommend',
    data: () => data,
  })
}

export function deleteUiElement(id: number | string | Array<number | string>) {
  return deleted<null>({
    url: '/ui/element',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function postUiElement(data: UiElementCreate) {
  return post<UiElementRecord>({
    url: '/ui/element',
    data: () => {
      return data
    },
  })
}

export function putUiElement(data: UiElementUpdate) {
  return put<UiElementSaved>({
    url: '/ui/element',
    data: () => {
      return data
    },
  })
}

export function putUiUiElementPutIsIframe(id: number, isIframe: number) {
  return put<null>({
    url: '/ui/element/iframe',
    data: () => {
      return {
        id: id,
        is_iframe: isIframe,
      }
    },
  })
}

export function postUiElementCheck(data: UiElementCheckRequest) {
  return post<UiElementCheckResult>({
    url: '/ui/element/check',
    data: () => {
      return data
    },
  })
}

export function postUiElementScan(data: {
  page_id: number | string
  workspace_id: string
  mode?: UiElementScanMode
}) {
  return post<UiElementScanResult>({
    url: '/ui/element/scan',
    data: () => data,
  })
}

export function putUiElementDeepCheckApply(data: {
  element_id: number | string
  task_id: number | string
}) {
  return put<UiElementAiState & { applied_slots: number[] }>({
    url: '/ui/element/check-result/apply',
    data: () => data,
  })
}

export function postUiElementOpenBrowser(data: {
  page_id: number | string
  test_env: number | string
}) {
  return post<UiDebugPageStepExecution>({
    url: '/ui/element/browser/open',
    data: () => data,
  })
}

export function getUiUiElementName(id: number | string) {
  return get<UiElementNameRecord[]>({
    url: '/ui/element/name',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function getUiElementUpload(data: FormData) {
  return post<null>({
    url: '/ui/element/upload',
    headers: {
      'Content-Type': 'multipart/form-data',
    },
    data: () => {
      return data
    },
  })
}
