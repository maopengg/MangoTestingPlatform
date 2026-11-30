import { deleted, get, post, put } from '@/api/http'
import { readUserNames, invalidateUserNames } from './user-name-cache'
import type { Response } from '@/api/http'
import type { UserConfigUpdate } from '@/types/user-config'
import { readApiOptionResponse, type ApiOption } from '@/api/option-response'

function userNamesChanged(response: Response) {
  if (response.code === 200) invalidateUserNames()
  return response
}

export function getUserName(force = false) {
  return readUserNames(() => get<ApiOption[]>({
    url: '/user/info/name',
    data: () => {
      return {}
    },
  }).then(readApiOptionResponse), force)
}

export function getUserDepartmentName() {
  return get<ApiOption[]>({
    url: '/user/info/department/name',
    data: () => {
      return {}
    },
  }).then(readApiOptionResponse)
}

export function getUserInfo(data: object) {
  return get({
    url: '/user/info',
    data: () => {
      return data
    },
  })
}

export function postUserInfo(data: object) {
  return post({
    url: '/user/info',
    data: () => {
      return data
    },
  }).then(userNamesChanged)
}

export function registerUser(data: object) {
  return post({
    url: '/user/info/register',
    data: () => {
      return data
    },
  }).then(userNamesChanged)
}

export function putUserInfo(data: object) {
  return put({
    url: '/user/info',
    data: () => {
      return data
    },
  }).then(userNamesChanged)
}

export function putUserApiKey(data: object) {
  return put({
    url: '/user/info/api-key',
    data: () => {
      return data
    },
  })
}

export function getCurrentUserAccess(token: string) {
  return get<unknown>({ url: '/user/info/access', data: () => ({}), headers: { Authorization: token } })
}

export function getCurrentUserApiKey(token?: string) {
  return get({
    url: '/user/info/api-key',
    ...(token ? { headers: { Authorization: token } } : {}),
    data: () => {
      return {}
    },
  })
}

export function deleteUserInfo(id: number | string | string[] | number[]) {
  return deleted({
    url: '/user/info',
    data: () => {
      return {
        id: id,
      }
    },
  }).then(userNamesChanged)
}

export function postUserPassword(data: object) {
  return put<unknown>({
    url: '/user/info/password',
    data: () => {
      return data
    },
  })
}

export function resetUserPassword(data: object) {
  return put({
    url: '/user/info/reset-password',
    data: () => data,
  })
}

export function resetOwnPassword() {
  return put<unknown>({ url: '/user/info/reset-own-password', data: () => ({}) })
}

export function resetUserApiKey(data: object) {
  return put({
    url: '/user/info/reset-api-key',
    data: () => data,
  })
}

export function getUserConfig(key?: string, context?: { token: string }) {
  return get<unknown>({
    url: '/user/info/config',
    data: () => key === undefined ? {} : { key },
    ...(context ? { headers: { Authorization: context.token } } : {}),
  })
}

export function updateUserConfig(data: UserConfigUpdate, context?: { token: string }) {
  return put<unknown>({ url: '/user/info/config', data: () => data,
    ...(context ? { headers: { Authorization: context.token } } : {}),
  })
}

export function clearUserConfig(data: { key: string }) {
  return deleted<unknown>({
    url: '/user/info/config',
    data: () => data,
  })
}
