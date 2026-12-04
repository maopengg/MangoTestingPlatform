import { deleted, get, post, put } from '@/api/http'
import type {
  UiAuthCachePreview, UiAuthConfigCreate, UiAuthConfigQuery, UiAuthConfigRecord, UiAuthConfigSaved,
  UiAuthConfigUpdate, UiAuthTaskResult,
} from './auth-config-types'

export function getUiAuthConfig(data: UiAuthConfigQuery) {
  return get<UiAuthConfigRecord[]>({
    url: '/ui/auth/config',
    data: () => data,
  })
}

export function postUiAuthConfig(data: UiAuthConfigCreate) {
  return post<UiAuthConfigSaved>({
    url: '/ui/auth/config',
    data: () => data,
  })
}

export function putUiAuthConfig(data: UiAuthConfigUpdate) {
  return put<UiAuthConfigSaved>({ url: '/ui/auth/config',
    data: () => data,
  })
}

export function deleteUiAuthConfig(id: number | string | string[] | number[]) {
  return deleted<null>({
    url: '/ui/auth/config',
    data: () => ({ id }),
  })
}

export function putUiAuthConfigStatus(id: number | string, status: number) {
  return put<null>({
    url: '/ui/auth/config/status',
    data: () => ({ id, status }),
  })
}

export function postUiAuthConfigRefresh(id: number | string) {
  return post<UiAuthCachePreview>({
    url: '/ui/auth/config/refresh',
    data: () => ({ id }),
  })
}

export function postUiAuthConfigClear(id: number | string) {
  return post<UiAuthCachePreview>({
    url: '/ui/auth/config/clear',
    data: () => ({ id }),
  })
}

export function getUiAuthConfigCache(id: number | string) {
  return get<UiAuthCachePreview>({
    url: '/ui/auth/config/cache',
    data: () => ({ id }),
  })
}

export function postUiAuthConfigAutoStart(id: number | string) {
  return post<UiAuthTaskResult>({
    url: '/ui/auth/config/auto/start',
    data: () => ({ id }),
  })
}

export function postUiAuthConfigAutoCapture(id: number | string) {
  return post<UiAuthTaskResult>({
    url: '/ui/auth/config/auto/capture',
    data: () => ({ id }),
  })
}
