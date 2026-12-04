import { get, type Response } from '@/api/http'
import request from '@/api/axios.config'
import type { AxiosResponse } from 'axios'
import type {
  ApiCallbackDeliveriesQuery, ApiCallbackDelivery, ApiCallbackDeliveryEvidence, ApiCallbackPage,
  ApiCallbackResultsQuery, ApiCallbackRun,
} from './callback-types'

export function getCallbackResults(data: ApiCallbackResultsQuery) {
  return get<ApiCallbackPage<ApiCallbackRun>>({ url: '/api/case/callback/results', data: () => data })
}

export function getCallbackDeliveries(data: ApiCallbackDeliveriesQuery & { delivery_id: number | string }): Promise<Response<ApiCallbackPage<ApiCallbackDeliveryEvidence>>>
export function getCallbackDeliveries(data: ApiCallbackDeliveriesQuery): Promise<Response<ApiCallbackPage<ApiCallbackDelivery>>>
export function getCallbackDeliveries(data: ApiCallbackDeliveriesQuery) {
  return get<ApiCallbackPage<ApiCallbackDelivery | ApiCallbackDeliveryEvidence>>({ url: '/api/case/callback/deliveries', data: () => data })
}

export interface CallbackEvidenceQuery {
  case_id: number | string
  run_id: number | string
  delivery_id: number | string
}

export function downloadCallbackEvidence(data: CallbackEvidenceQuery): Promise<AxiosResponse<Blob>> {
  return request.get<Blob>('/api/case/callback/evidence/download', { params: data, responseType: 'blob' })
}
