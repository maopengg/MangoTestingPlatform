import { get, post } from '@/api/http'
import request from '@/api/axios.config'
import type {
  ReportApiExportRequest, ReportApiExportTask, ReportDispositionRequest, ReportExecutionCapacity,
  ReportRetryAllQuery, ReportRetryAllResult, ReportTraceQuery, ReportTraceResult, TestSuiteDetailQuery,
  TestSuiteDetailRecord, TestSuiteDetailResult, TestSuiteDetailShareQuery, TestSuiteFailureReasons,
  TestSuiteResultOption, TestSuiteSummary,
} from './test-suite-detail-types'
import type { TestSuiteFilters, TestSuiteOverview } from './test-suite-types'

export function updateReportDisposition(id: number | string, data: ReportDispositionRequest) {
  return post<ReportDispositionRequest>({ url: 'test/suite/details/disposition', data: () => ({ id, ...data }) })
}

export function getSystemTestSuiteDetails(data: TestSuiteDetailQuery) {
  return get<TestSuiteDetailRecord[]>({
    url: 'system/test/suite/details',
    data: () => {
      return data
    },
  })
}

export function getSystemTestSuiteDetailsReport(data: TestSuiteFilters = {}) {
  return get<TestSuiteOverview>({
    url: 'system/test/suite/details/report',
    data: () => data,
  })
}

export function getSystemTestSuiteDetailsExecutionOptions() {
  return get<ReportExecutionCapacity>({
    url: 'system/test/suite/details/execution/options',
    data: () => ({}),
  })
}

export function getSystemTestSuiteDetailsAllRetry(
  test_suite_id: number | string,
  testEnv?: number | null,
  apiConcurrencyLimit?: number | null,
  confirmInfrastructureRetry = false
) {
  return get<ReportRetryAllResult>({
    url: 'system/test/suite/details/all/retry',
    data: () => {
      const params: ReportRetryAllQuery = {
        test_suite_id: test_suite_id,
        test_env: testEnv,
        confirm_infrastructure_retry: confirmInfrastructureRetry,
      }
      if (apiConcurrencyLimit !== null && apiConcurrencyLimit !== undefined) {
        params.api_concurrency_limit = apiConcurrencyLimit
      }
      return params
    },
  })
}
export function getSystemTestSuiteDetailsRetry(id: number | string, confirmInfrastructureRetry = false) {
  return get<null>({
    url: 'system/test/suite/details/retry',
    data: () => {
      return { id: id, confirm_infrastructure_retry: confirmInfrastructureRetry }
    },
  })
}

export function retryFailedReportCases(testSuiteId: number | string, confirmInfrastructureRetry = false) {
  return post<{ retry_count: number }>({
    url: 'system/test/suite/details/failed/retry',
    data: () => ({ test_suite_id: testSuiteId, confirm_infrastructure_retry: confirmInfrastructureRetry }),
  })
}

export function getSystemTestSuiteDetailsSummary(test_suite_id: number) {
  return get<TestSuiteSummary>({
    url: 'system/test/suite/details/summary',
    data: () => {
      return { test_suite_id: test_suite_id }
    },
  })
}

export function getSystemTestSuiteDetailsExecutionTrace(data: ReportTraceQuery) {
  return get<ReportTraceResult>({
    url: 'system/test/suite/details/execution-trace',
    data: () => data,
  })
}

export function getSystemTestSuiteDetailsShare(data: TestSuiteDetailShareQuery, silentError = false) {
  return get<TestSuiteDetailRecord[]>({
    url: 'system/test/suite/details/share',
    silentError,
    data: () => {
      return data
    },
  })
}

export function getSystemTestSuiteDetailsResultShare(
  testSuiteDetailId: number | string,
  resultId?: number | string | null
) {
  return get<TestSuiteDetailResult | null>({
    url: 'system/test/suite/details/result/share',
    data: () => {
      const params: { test_suite_detail_id: number | string; result_id?: number | string } = { test_suite_detail_id: testSuiteDetailId }
      if (resultId !== null && resultId !== undefined && resultId !== '') {
        params.result_id = resultId
      }
      return params
    },
  })
}

export function getSystemTestSuiteDetailsResultOptionsShare(
  testSuiteDetailId: number | string,
  limit = 20
) {
  return get<TestSuiteResultOption[]>({
    url: 'system/test/suite/details/result/options/share',
    data: () => {
      return { test_suite_detail_id: testSuiteDetailId, limit }
    },
  })
}

export function getSystemTestSuiteDetailsSummaryShare(test_suite_id: number | string, silentError = false) {
  return get<TestSuiteSummary>({
    url: 'system/test/suite/details/summary/share',
    silentError,
    data: () => {
      return { test_suite_id: test_suite_id }
    },
  })
}

export function getSystemTestSuiteDetailsFailureReasonsShare(test_suite_id: number | string, silentError = false) {
  return get<TestSuiteFailureReasons>({
    url: 'system/test/suite/details/failure-reasons/share',
    silentError,
    data: () => {
      return { test_suite_id: test_suite_id }
    },
  })
}

export function postSystemTestSuiteDetailsApiExport(data: ReportApiExportRequest) {
  return post<ReportApiExportTask>({
    url: 'system/test/suite/details/api/export',
    data: () => data,
  })
}

export function getSystemTestSuiteDetailsApiExportStatus(task_id: string) {
  return get<ReportApiExportTask>({
    url: 'system/test/suite/details/api/export/status',
    data: () => ({ task_id }),
  })
}

export function downloadSystemTestSuiteDetailsApiExport(task_id: string): Promise<import('axios').AxiosResponse<Blob>> {
  return request.get<Blob>('system/test/suite/details/api/export/download', {
    params: { task_id },
    responseType: 'blob',
  })
}
