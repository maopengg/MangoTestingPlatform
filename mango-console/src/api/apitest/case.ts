import type { ApiOption } from '@/api/option-response'
import { deleted, get, post, put, type Response } from '@/api/http'
import request from '@/api/axios.config'
import type { AxiosResponse } from 'axios'
import type { ApiCaseStepDebugRequest, ApiCaseStepDebugResult } from './case-execution-types'
import type { ExecutionResultSummary } from '@/api/system/reports/execution-result-types'
import type {
  ApiCaseConfigurationSummaryBatch,
  ApiCaseConfigurationDetails,
} from '@/types/apitest/case'

import type {
  ApiCaseCreate, ApiCaseDataFactoryPayload, ApiCasePayload, ApiCaseQuery,
  ApiCaseBatchResult, ApiCaseBoundTask, ApiCaseDataFactoryQuery, ApiCaseExecutionCapacity,
  ApiCaseFactoryPreview, ApiCaseFactoryPreviewRequest, ApiCaseFactoryRecord, ApiCaseFactorySaved, ApiCaseRecord, ApiCaseRelatedTask, ApiCaseSaved,
} from './case-types'

export function getApiCase(data: ApiCaseQuery) {
  return get<ApiCaseRecord[]>({
    url: '/api/case',
    data: () => {
      return data
    },
  }).then(response => ({
    ...response,
    data: (response.data || []).map(record => ({
      ...record,
      expected_update_time: record.expected_update_time ?? record.update_time,
    })),
  }))
}

export function getApiCaseConfigurationSummary(caseIds: number[]) {
  return get<ApiCaseConfigurationSummaryBatch>({
    url: '/api/case/configuration/summary',
    data: () => ({ case_ids: caseIds.join(','), include_test_points: true }),
    silentError: true,
  })
}

export interface ApiCaseVersionResult {
  publication_status: 'unpublished' | 'prepublished' | 'published'
  label: string
  status: number | null
  test_env: number | null
  phase?: string | null
  started_at: string | null
  trace_id: string | null
  release_id: number | null
}

export function getApiCaseVersionResults(id: number) {
  return get<ApiCaseVersionResult[]>({
    url: '/api/case/results/versions',
    data: () => ({ id }),
  })
}

export function getApiCaseConfigurationDetails(id: number, page: number, pageSize: number) {
  return get<ApiCaseConfigurationDetails>({
    url: '/api/case/configuration/details',
    data: () => ({ id, page, pageSize }),
    silentError: true,
  })
}

export function getApiCaseBoundTasks(id: number | string) {
  return get<ApiCaseBoundTask[]>({
    url: '/api/case/bound/tasks',
    data: () => ({ id }),
  })
}

export function getApiCaseRelatedTasks(id: number | string) {
  return get<ApiCaseRelatedTask[]>({
    url: '/api/case/related/tasks',
    data: () => ({ id }),
  })
}

export function postApiCase(data: ApiCaseCreate) {
  return post<ApiCaseSaved>({
    url: '/api/case',
    data: () => {
      return data
    },
  })
}

export function putApiCase(data: ApiCasePayload) {
  return put<ApiCaseSaved>({
    url: '/api/case',
    data: () => {
      return data
    },
  })
}

export function deleteApiCase(id: number | string[] | number[]) {
  return deleted<null>({
    url: '/api/case',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function getApiCaseRun(
  caseId: number | string,
  test_env: number | string,
  caseSort: number | string | null,
  releaseId?: number | null,
  versionToken?: string
) {
  return get<ExecutionResultSummary | null>({
    url: '/api/case/test',
    data: () => {
      return {
        case_id: caseId,
        test_env: test_env,
        case_sort: caseSort,
        release_id: releaseId,
        version_token: versionToken,
      }
    },
  })
}

export function getApiCaseRunRaw(
  caseId: number | string,
  test_env: number | string,
  caseSort: number | string | null,
  releaseId?: number | null
): Promise<AxiosResponse<Response<ExecutionResultSummary | null>>> {
  return request.get<Response<ExecutionResultSummary | null>>('/api/case/test', {
    params: {
      case_id: caseId,
      test_env,
      case_sort: caseSort,
      release_id: releaseId,
    },
  })
}

export function postApiCaseStepDebugRaw(data: ApiCaseStepDebugRequest): Promise<AxiosResponse<Response<ApiCaseStepDebugResult | null>>> {
  return request.post<Response<ApiCaseStepDebugResult | null>>('/api/case/step/debug', data)
}

export function getApiCaseExecutionOptions() {
  return get<ApiCaseExecutionCapacity>({
    url: '/api/case/execution/options',
    data: () => ({}),
  })
}

export function postApiCaseBatchRun(
  caseIds: number[],
  test_env: number | string,
  executionName: string,
  apiConcurrencyLimit?: number | null,
  executionVersion: 'editing' | 'prepublished' | 'published' = 'editing'
) {
  return post<ApiCaseBatchResult>({
    url: '/api/case/batch',
    data: () => {
      return {
        case_id_list: caseIds,
        test_env: test_env,
        execution_name: executionName,
        api_concurrency_limit: apiConcurrencyLimit,
        execution_version: executionVersion,
      }
    },
  })
}

export function postApiCaseCody(caseId: number) {
  return post<ApiCaseRecord>({
    url: '/api/case/copy',
    data: () => {
      return {
        case_id: caseId,
      }
    },
  })
}

export function getApiCaseName(moduleId: number | string) {
  return get<ApiOption[]>({
    url: '/api/case/name',
    data: () => {
      return {
        module_id: moduleId,
      }
    },
  })
}

export function getApiCaseDataFactory(data: ApiCaseDataFactoryQuery) {
  return get<ApiCaseFactoryRecord[]>({
    url: '/api/case/data-factory',
    data: () => data,
  })
}

export function postApiCaseDataFactory(data: ApiCaseDataFactoryPayload) {
  return post<ApiCaseFactorySaved>({
    url: '/api/case/data-factory',
    data: () => data,
  })
}

export function putApiCaseDataFactory(data: ApiCaseDataFactoryPayload) {
  return put<ApiCaseFactorySaved>({
    url: '/api/case/data-factory',
    data: () => data,
  })
}

export function putApiCaseDataFactorySort(data: {
  case_sort_list: Array<{ id: number; sort: number }>
}) {
  return put<null>({
    url: '/api/case/data-factory/sort',
    data: () => data,
  })
}

export function deleteApiCaseDataFactory(id: number | string[] | number[]) {
  return deleted<null>({
    url: '/api/case/data-factory',
    data: () => ({ id }),
  })
}

export function postApiCaseDataFactoryPreview(data: ApiCaseFactoryPreviewRequest) {
  return post<ApiCaseFactoryPreview>({
    url: '/api/case/data-factory/preview',
    data: () => data,
  })
}
