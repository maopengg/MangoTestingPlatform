import { deleted, get, post, put } from '@/api/http'
import type {
  ApiAuthCache, ApiAuthConfigCreate, ApiAuthConfigQuery, ApiAuthConfigRecord, ApiAuthConfigSaved,
  ApiAuthConfigUpdate, ApiAuthSourceQuery, ApiAuthVariableOption, ApiAuthVariableQuery,
} from './auth-config-types'

export function getApiAuthTargets(data: ApiAuthSourceQuery) {
  return get<Array<{ value: string; label: string }>>({ url: '/api/auth/config/targets', data: () => data })
}

export function getApiAuthPublicVariables(data: ApiAuthVariableQuery) {
  return get<ApiAuthVariableOption[]>({ url: '/api/auth/config/public-variables', data: () => data })
}

export function getApiAuthConfig(data: ApiAuthConfigQuery) {
  return get<ApiAuthConfigRecord[]>({
    url: '/api/auth/config',
    data: () => data,
  })
}

export function postApiAuthConfig(data: ApiAuthConfigCreate) {
  return post<ApiAuthConfigSaved>({
    url: '/api/auth/config',
    data: () => data,
  })
}

export function putApiAuthConfig(data: ApiAuthConfigUpdate) {
  return put<ApiAuthConfigSaved>({ url: '/api/auth/config',
    data: () => data,
  })
}

export function deleteApiAuthConfig(id: number | string[] | number[]) {
  return deleted<null>({
    url: '/api/auth/config',
    data: () => ({ id }),
  })
}

export function putApiAuthConfigStatus(id: number, status: number) {
  return put<null>({
    url: '/api/auth/config/status',
    data: () => ({ id, status }),
  })
}

export function postApiAuthConfigRefresh(id: number) {
  return post<ApiAuthCache>({
    url: '/api/auth/config/refresh',
    data: () => ({ id }),
  })
}

export function postApiAuthConfigClear(id: number) {
  return post<ApiAuthCache>({
    url: '/api/auth/config/clear',
    data: () => ({ id }),
  })
}

export function getApiAuthConfigCache(id: number) {
  return get<ApiAuthCache>({
    url: '/api/auth/config/cache',
    data: () => ({ id }),
  })
}
