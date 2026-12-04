import { get, post } from '@/api/http'
import type {
  TestSuiteNoticeRequest, TestSuiteQuery, TestSuiteRecord, TestSuiteStopResult,
} from './test-suite-types'
import type { DiagnosticMarkdownResult } from '@/api/system/scheduling/tasks'

export function getSystemTestSuite(data: TestSuiteQuery) {
  return get<TestSuiteRecord[]>({
    url: 'system/test/suite',
    data: () => {
      return data
    },
  })
}

export function postSystemTestSuiteSendNotice(data: TestSuiteNoticeRequest) {
  return post<null>({
    url: 'system/test/suite/send/notice',
    data: () => {
      return data
    },
  })
}

export function postSystemTestSuiteStop(id: number | string) {
  return post<TestSuiteStopResult>({
    url: 'system/test/suite/stop',
    data: () => ({ id }),
  })
}

export function getSystemTestSuiteShare(id: number | string, silentError = false) {
  return get<TestSuiteRecord>({
    url: 'system/test/suite/share',
    silentError,
    data: () => {
      return { id: id }
    },
  })
}

export function getSystemTestSuiteDiagnosticMarkdown(id: number | string, silentError = false) {
  return get<DiagnosticMarkdownResult>({
    url: 'system/test/suite/diagnostic/markdown',
    silentError,
    data: () => ({ id }),
  })
}
