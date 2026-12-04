import { deleted, get, post, put } from '@/api/http'
import type { ApiCaseParameterRecord, ApiCaseParameterSaved } from './case-types'
import type { JsonObject, JsonValue } from '@/types/apitest/case'
import type {
  ApiAssertionVerifyPayload,
  ApiAssertionVerifyResult,
  ApiCaseParameterPayload,
  ApiCaseParameterQuery,
} from '@/types/apitest/case-parameter'

export function getApiCaseDetailedParameter(data: ApiCaseParameterQuery) {
  return get<ApiCaseParameterRecord[]>({
    url: '/api/case/detailed/parameter',
    losslessJson: true,
    data: () => {
      return data
    },
  })
}

export function postApiCaseDetailedParameter(data: ApiCaseParameterPayload) {
  return post<ApiCaseParameterSaved>({
    url: '/api/case/detailed/parameter',
    losslessJson: true,
    data: () => {
      return data
    },
  })
}

export function postApiCaseDetailedParameterCopy(
  data: ApiCaseParameterPayload & { id: number | null }
) {
  return post<ApiCaseParameterRecord>({
    url: '/api/case/detailed/parameter/copy',
    losslessJson: true,
    data: () => {
      return data
    },
  })
}

export function putApiCaseDetailedParameter(data: ApiCaseParameterPayload) {
  return put<ApiCaseParameterSaved>({
    url: '/api/case/detailed/parameter',
    losslessJson: true,
    data: () => {
      return data
    },
  })
}

export function deleteApiCaseDetailedParameter(id: number | string[] | number[]) {
  const data = {
    id: id,
  }
  return deleted<null>({
    url: '/api/case/detailed/parameter',
    data: () => {
      return data
    },
  })
}

export function postCaseDetailedParameterTestExtractResponseAfter(
  type: string,
  expression: Record<string, unknown> | string,
  response: Record<string, unknown> | string
) {
  return post<{ key: string; value: JsonValue }>({
    url: '/api/case/detailed/parameter/test/extract/response/after',
    data: () => {
      return {
        type: type,
        expression: expression,
        response: response,
      }
    },
  })
}

export function putSetSchema(id: number) {
  return put<JsonObject>({
    url: '/api/case/detailed/parameter/schema',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function postVerifyApiCaseAssertions(data: ApiAssertionVerifyPayload) {
  return post<ApiAssertionVerifyResult>({
    url: '/api/case/detailed/parameter/assertion/verify',
    data: () => data,
  })
}
