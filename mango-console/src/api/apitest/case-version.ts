import { deleted, get, post } from '@/api/http'
import type { ApiCaseConfigurationItem } from '@/types/apitest/case'
import type { ApiCaseRelease, ApiCaseVersionCommand, ApiCaseVersionDetail } from '@/types/apitest/case-version'

export interface PublicationReviewSummary {
  id: number
  name: string
  owner: string
  product: string
  module: string
  status: number | null
  publication_status: 'unpublished' | 'prepublished' | 'published'
  scenario_tags: string[]
  sql_count: number
  factory_count: number
  revision_id?: number | null
  release_id?: number | null
  expected_update_time?: string
  configuration_details?: ApiCaseConfigurationItem[]
  eligibility_reasons: string[]
}

interface ApiCasePublicationReview extends PublicationReviewSummary {
  publication_status: 'prepublished'
  release_id: number
  expected_update_time: string
  configuration_details: ApiCaseConfigurationItem[]
}

export function getApiCasePublicationReviewBatch(caseIds: number[]) {
  return get<ApiCasePublicationReview[]>({
    url: '/api/case/prepublication/review/batch',
    data: () => ({ case_ids: caseIds.join(',') }),
    silentError: true,
  })
}

export function getApiCaseVersions(caseId: number | string) {
  return get<ApiCaseRelease[]>({
    url: '/api/case/version',
    data: () => ({ case_id: caseId, page: 1, pageSize: 100 }),
  })
}

export function getApiCaseVersionDetail(releaseId: number) {
  return get<ApiCaseVersionDetail>({
    url: '/api/case/version/detail',
    losslessJson: true,
    data: () => ({ id: releaseId }),
  })
}

export function freezeApiCaseDraft(data: ApiCaseVersionCommand) {
  return post<ApiCaseRelease>({ url: '/api/case/version/freeze', data: () => data })
}

export function submitApiCasePrepublication(caseId: number, releaseId: number, expectedUpdateTime: string) {
  return post<ApiCaseRelease>({
    url: '/api/case/prepublication',
    data: () => ({ case_id: caseId, release_id: releaseId, expected_update_time: expectedUpdateTime }),
  })
}

export function approveApiCasePrepublication(caseId: number, expectedUpdateTime: string) {
  return post<ApiCaseRelease>({
    url: '/api/case/prepublication/approve',
    data: () => ({ case_id: caseId, expected_update_time: expectedUpdateTime }),
  })
}

export interface ApiCaseBatchApprovalItem {
  case_id: number
  release_id: number
  expected_update_time: string
}

export interface ApiCaseBatchApprovalResult {
  case_id: number
  release_id: number
  version_no: number
}

export function approveApiCasePrepublicationBatch(cases: ApiCaseBatchApprovalItem[]) {
  return post<ApiCaseBatchApprovalResult[]>({
    url: '/api/case/prepublication/approve/batch',
    data: () => ({ cases }),
    silentError: true,
  })
}

export function revertApiCasePrepublication(caseId: number, expectedUpdateTime: string) {
  return deleted<ApiCaseRelease>({
    url: '/api/case/prepublication',
    data: () => ({ case_id: caseId, expected_update_time: expectedUpdateTime }),
  })
}

export function unpublishApiCaseRelease(caseId: number, releaseId: number, expectedUpdateTime: string) {
  return post<ApiCaseRelease>({
    url: '/api/case/release/unpublish',
    data: () => ({ case_id: caseId, release_id: releaseId, expected_update_time: expectedUpdateTime }),
  })
}

export function checkoutApiCaseVersion(caseId: number, releaseId: number, expectedUpdateTime: string) {
  return post<ApiCaseRelease>({
    url: '/api/case/version/checkout',
    data: () => ({ case_id: caseId, release_id: releaseId, expected_update_time: expectedUpdateTime }),
  })
}

export function deleteApiCaseVersion(caseId: number, releaseId: number, expectedUpdateTime: string) {
  return deleted<{ case_id: number; release_id: number }>({
    url: '/api/case/version',
    data: () => ({ case_id: caseId, release_id: releaseId, expected_update_time: expectedUpdateTime }),
  })
}
