import { deleted, get, post } from '@/api/http'
import type {
  ApiCaseRevisionCheckoutImpact,
  ApiCaseRevisionDetail,
  ApiCaseRelease,
  ApiCaseRevisionListItem,
  CreateApiCaseRevisionPayload,
} from '@/types/apitest/case-version'

export function getApiCaseRevisionList(caseId: number | string) {
  return get<ApiCaseRevisionListItem[]>({
    url: '/api/case/revision',
    data: () => ({ case_id: caseId }),
  })
}

export function getApiCaseRevisionDetail(revisionId: number) {
  return get<ApiCaseRevisionDetail>({
    url: '/api/case/revision/detail',
    losslessJson: true,
    data: () => ({ id: revisionId }),
  })
}

export function createApiCaseRevision(data: CreateApiCaseRevisionPayload) {
  return post<ApiCaseRevisionListItem>({
    url: '/api/case/revision',
    data: () => data,
  })
}

export function submitApiCasePrepublication(caseId: number, revisionId: number) {
  return post<{ case_id: number; prepublished_revision_id: number }>({
    url: '/api/case/prepublication',
    data: () => ({ case_id: caseId, revision_id: revisionId }),
  })
}

export function approveApiCasePrepublication(caseId: number) {
  return post<ApiCaseRelease>({
    url: '/api/case/prepublication/approve',
    data: () => ({ case_id: caseId }),
  })
}

export function revertApiCasePrepublication(caseId: number) {
  return deleted<{ case_id: number; prepublished_revision_id: null }>({
    url: '/api/case/prepublication',
    data: () => ({ case_id: caseId }),
  })
}

export function unpublishApiCaseRelease(caseId: number, releaseId: number) {
  return post<ApiCaseRelease>({
    url: '/api/case/release/unpublish',
    data: () => ({ case_id: caseId, release_id: releaseId }),
  })
}

export function getApiCaseRevisionCheckoutImpact(caseId: number, revisionId: number) {
  return get<ApiCaseRevisionCheckoutImpact>({
    url: '/api/case/revision/checkout/impact',
    data: () => ({ case_id: caseId, revision_id: revisionId }),
  })
}

export function checkoutApiCaseRevision(
  caseId: number,
  revisionId: number,
  restoreMissingDependencies: boolean
) {
  return post<{ case_id: number }>({
    url: '/api/case/revision/checkout',
    data: () => ({
      case_id: caseId,
      revision_id: revisionId,
      restore_missing_dependencies: restoreMissingDependencies,
    }),
  })
}

export function deleteApiCaseRevision(caseId: number | string, revisionId: number) {
  return deleted<{ revision_id: number; revision_no: number; detached_report_detail_count: number }>({
    url: '/api/case/revision',
    data: () => ({ case_id: Number(caseId), revision_id: revisionId }),
  })
}
