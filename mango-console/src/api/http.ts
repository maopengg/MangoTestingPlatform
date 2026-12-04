import { AxiosResponse } from 'axios'
import request from './axios.config'
import { handleAuthExpired, isAuthExpiredResponse } from './auth-expired'
import { ApiBusinessError } from './errors'
import { isErrorReported, isSilentLoadRequest, markErrorReported, reportLoadError } from '@/utils/request/load-error'
import { normalizeEmptyListTotal } from '@/utils/request/api-response'
import {
  containsLosslessJsonNumber,
  parseApiConfigLosslessJson,
  stringifyLosslessJson,
} from '@/utils/serialization/lossless-json'

// 定义请求选项
export interface HttpOption {
  url: string
  data?: unknown
  method?: string
  headers?: Record<string, string>
  losslessJson?: boolean
  silentError?: boolean
  timeout?: number
}

// 定义响应数据选项，这个需要根据后台人员给的实际字段来配置
export interface Response<T = unknown> {
  totalSize: number
  code: number
  msg: string
  data: T
}

// 通用的http请求方法，需要自己指定 'POST' 还是 'GET' 请求
export function http<T = unknown, R extends Response<T> = Response<T>>({
  url,
  data,
  method,
  headers,
  losslessJson,
  silentError,
  timeout,
}: HttpOption): Promise<R> {
  silentError = silentError ?? isSilentLoadRequest()
  const successHandler = (res: AxiosResponse<R>) => {
    if (res.data.code === 200) {
      return normalizeEmptyListTotal(res.data)
    } else if (!res.data.msg) {
      return res.data
    }
    const error = new ApiBusinessError(res.data.msg || '请求失败，未知异常', res.data.code)
    if (isAuthExpiredResponse(res.status, res.data.code, res.data.msg)) {
      handleAuthExpired(res.data.msg)
      markErrorReported(error)
    } else if (!silentError) {
      reportLoadError(error, res.data.msg)
    } else {
      markErrorReported(error)
    }
    throw error
  }
  const failHandler = (error: Response<Error>) => {
    const failure = new Error(error.msg || '请求失败，未知异常')
    if (isErrorReported(error)) markErrorReported(failure)
    throw failure
  }
  method = method || 'GET'
  const params = Object.assign(typeof data === 'function' ? data() : data || {}, {})
  const requestData = containsLosslessJsonNumber(params) ? stringifyLosslessJson(params) : params
  const requestConfig = {
    headers,
    silentError,
    ...(timeout === undefined ? {} : { timeout }),
    ...(losslessJson
      ? {
          transformResponse: [
            (responseData: unknown) =>
              typeof responseData === 'string' && responseData
                ? parseApiConfigLosslessJson(responseData)
                : responseData,
          ],
        }
      : {}),
  }
  return method === 'GET'
    ? request.get<R>(url, { params, ...requestConfig }).then(successHandler, failHandler)
    : method === 'DELETE'
    ? request.delete<R>(url, { params, ...requestConfig }).then(successHandler, failHandler)
    : method === 'PUT'
    ? request.put<R>(url, requestData, requestConfig).then(successHandler, failHandler)
    : request.post<R>(url, requestData, requestConfig).then(successHandler, failHandler)
}

// 请求方式被固定成 'GET'的请求方法
export function get<T = unknown>({
  url,
  data,
  method = 'GET',
  losslessJson,
  silentError,
  timeout,
}: HttpOption): Promise<Response<T>> {
  return http<T>({
    url,
    method,
    data,
    losslessJson,
    silentError,
    timeout,
  })
}

// 请求方式被固定成 'POST'的请求方法
export function post<T = unknown>({
  url,
  data,
  method = 'POST',
  headers,
  losslessJson,
  silentError,
}: HttpOption): Promise<Response<T>> {
  return http<T>({
    url,
    method,
    data,
    headers,
    losslessJson,
    silentError,
  })
}

export function put<T = unknown, R extends Response<T> = Response<T>>({
  url,
  data,
  method = 'PUT',
  losslessJson,
  silentError,
}: HttpOption): Promise<R> {
  return http<T, R>({
    url,
    method,
    data,
    losslessJson,
    silentError,
  })
}

export function deleted<T = unknown>({
  url,
  data,
  method = 'DELETE',
  silentError,
}: HttpOption): Promise<Response<T>> {
  return http<T>({
    url,
    method,
    data,
    silentError,
  })
}
