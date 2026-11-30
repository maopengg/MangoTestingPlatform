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
  data?: any
  method?: string
  headers?: any
  losslessJson?: boolean
  silentError?: boolean
  timeout?: number
}

// 定义响应数据选项，这个需要根据后台人员给的实际字段来配置
export interface Response<T = any> {
  totalSize: number | 0
  code: number
  msg: string
  data: T
}

// 通用的http请求方法，需要自己指定 'POST' 还是 'GET' 请求
export function http<T = any>({
  url,
  data,
  method,
  headers,
  losslessJson,
  silentError,
  timeout,
}: HttpOption) {
  silentError = silentError ?? isSilentLoadRequest()
  const successHandler = (res: AxiosResponse<Response<T>>) => {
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
            (responseData: any) =>
              typeof responseData === 'string' && responseData
                ? parseApiConfigLosslessJson(responseData)
                : responseData,
          ],
        }
      : {}),
  }
  return method === 'GET'
    ? request.get(url, { params, ...requestConfig }).then(successHandler, failHandler)
    : method === 'DELETE'
    ? request.delete(url, { params, ...requestConfig }).then(successHandler, failHandler)
    : method === 'PUT'
    ? request.put(url, requestData, requestConfig).then(successHandler, failHandler)
    : request.post(url, requestData, requestConfig).then(successHandler, failHandler)
}

// 请求方式被固定成 'GET'的请求方法
export function get<T = any>({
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
export function post<T = any>({
  url,
  data,
  method = 'POST',
  headers,
  losslessJson,
  silentError,
}: HttpOption): Promise<Response> {
  return http<T>({
    url,
    method,
    data,
    headers,
    losslessJson,
    silentError,
  })
}

export function put<T = any>({
  url,
  data,
  method = 'PUT',
  losslessJson,
  silentError,
}: HttpOption): Promise<Response> {
  return http<T>({
    url,
    method,
    data,
    losslessJson,
    silentError,
  })
}

export function deleted<T = any>({
  url,
  data,
  method = 'DELETE',
  silentError,
}: HttpOption): Promise<Response> {
  return http<T>({
    url,
    method,
    data,
    silentError,
  })
}
