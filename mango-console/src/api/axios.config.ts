import Axios, { AxiosResponse } from 'axios'
import qs from 'qs'
import { normalizeIdSearchParams } from '@/utils/search/id-search'
import CustomRequestInterceptor from './interceptors/CustomRequestInterceptor'
import UserTokenExpiredInterceptor from './interceptors/UserTokenExpiredInterceptor'
import { markErrorReported, reportLoadError } from '@/utils/request/load-error'
import { normalizeEmptyListTotal } from '@/utils/request/api-response'

const deploymentConfig: { apiBase?: string; socketURL?: string; storageBase?: string } =
  typeof window === 'undefined'
    ? {}
    : ((window as Record<string, unknown>).__MANGO_CONFIG__ as
        | { apiBase?: string; socketURL?: string; storageBase?: string }
        | undefined) || {}

function currentWebSocketURL(): string {
  if (typeof window === 'undefined') {
    return ''
  }
  const host = window.location.port === '5173'
    ? `${window.location.hostname}:8011`
    : window.location.host
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${host}/ws/web/socket?`
}

function currentApiHost(): string {
  if (typeof window === 'undefined') {
    return ''
  }
  if (window.location.port === '5173') {
    return `${window.location.hostname}:8000`
  }
  return window.location.host
}

function currentBaseURL(): string {
  if (typeof deploymentConfig.apiBase === 'string') return deploymentConfig.apiBase
  const envBaseURL = import.meta.env.VITE_APP_BASE_URL || ''
  if (typeof window === 'undefined') {
    return envBaseURL
  }
  if (window.location.port === '5173' && (!envBaseURL || envBaseURL.startsWith('/'))) {
    const protocol = window.location.protocol
    return `${protocol}//${currentApiHost()}${envBaseURL || '/api'}`
  }
  return envBaseURL
}

export const baseURL = currentBaseURL()
export const minioURL = deploymentConfig.storageBase ?? import.meta.env.VITE_APP_MINIO_URL
export const webSocketURL = deploymentConfig.socketURL || import.meta.env.VITE_APP_SOCKET_URL || currentWebSocketURL()

export const CONTENT_TYPE = 'Content-Type'

export const FORM_URLENCODED = 'application/x-www-form-urlencoded; charset=UTF-8'

export const APPLICATION_JSON = 'application/json; charset=UTF-8'

const service = Axios.create({
  baseURL,
  timeout: 10 * 60 * 1000,
})

const HTTP_ERROR_MESSAGE_MAP: Record<number, string> = {
  502: '服务网关异常，请稍后重试',
  503: '服务暂时不可用，请稍后重试或联系管理员检查服务状态',
  504: '服务响应超时，请稍后重试',
}

interface HttpErrorLike {
  response?: { status?: number; data?: { msg?: string } }
}

function getHttpErrorMessage(error: HttpErrorLike): string {
  const status = error.response?.status
  const responseMessage = error.response?.data?.msg
  if (responseMessage) {
    return responseMessage
  }
  if (status && HTTP_ERROR_MESSAGE_MAP[status]) {
    return HTTP_ERROR_MESSAGE_MAP[status]
  }
  if (!error.response) {
    return '服务连接异常，请检查网络或稍后重试'
  }
  return '服务器异常，请稍后重试'
}

// 在正式发送请求之前进行拦截配置
service.interceptors.request.use(
  (config) => {
    if (config.method?.toLowerCase() === 'get' && config.params &&
        typeof config.params === 'object' && !(config.params instanceof URLSearchParams)) {
      config.params = normalizeIdSearchParams(config.params)
    }
    !config.headers && (config.headers = {})
    if (!config.headers[CONTENT_TYPE]) {
      config.headers[CONTENT_TYPE] = APPLICATION_JSON
    }
    if (config.headers[CONTENT_TYPE] === FORM_URLENCODED) {
      config.data = qs.stringify(config.data)
    }
    return CustomRequestInterceptor(config)
  },
  (error) => {
    return Promise.reject(error.response)
  }
)

// 在接口返回数据的时候进行一次拦截
service.interceptors.response.use(
  (response: AxiosResponse): AxiosResponse => {
    UserTokenExpiredInterceptor(response)
    if (response.status === 200) {
      return { ...response, data: normalizeEmptyListTotal(response.data) }
    } else {
      throw new Error(response.status.toString())
    }
  },
  (error) => {
    if ([401, 403, 429].includes(error.response?.status)) {
      UserTokenExpiredInterceptor(error.response)
      return error.response
    }
    const message = getHttpErrorMessage(error)
    const failure = { code: error.response?.status || 500, msg: message }
    if (error.config?.silentError) markErrorReported(failure)
    else reportLoadError(failure, message)
    if (import.meta.env.MODE === 'dev') {
      console.log(error)
    }
    return Promise.reject(failure)
  }
)

export default service
