import { deleted, get, post, put } from '@/api/http'
import { readUserNames, invalidateUserNames } from './user-name-cache'
import type { Response } from '@/api/http'
import type { UserConfigClearResult, UserConfigRequestContext, UserConfigUpdate, UserConfigUpdateResponse } from './config-types'
import { readApiOptionResponse, type ApiOption } from '@/api/option-response'
import type { PersonalAccess, UserApiKey, UserConfigItem, UserDirectoryRow, UserSavedRecord } from './profile-types'

export interface UserInfoPayload {
  name?: string
  username?: string
  password?: string
  role?: number | string | null
  department_ids?: Array<number | string>
  is_super_admin?: boolean
}

export interface UserRegisterPayload {
  name: string
  email: string
  role?: number | string | null
  is_super_admin?: boolean
}

export type UserInfoCreate = UserInfoPayload & { name: string; username: string }
export type UserInfoUpdate = UserInfoPayload & { id: number | string }

export interface UserDirectoryQuery {
  page?: number
  pageSize?: number
  id?: number | string
  id__in?: string
  name?: number | string
  username?: number | string
}

export interface UserPasswordPayload {
  id?: number
  password: string
  new_password: string
  confirm_password: string
  email?: string
}

function userNamesChanged<T>(response: Response<T>): Response<T> {
  if (response.code === 200) invalidateUserNames()
  return response
}

export function getUserName(force = false): Promise<Response<ApiOption[]>> {
  return readUserNames(() => get<ApiOption[]>({
    url: '/user/info/name',
    data: () => {
      return {}
    },
  }).then(readApiOptionResponse), force)
}

export function getUserDepartmentName(): Promise<Response<ApiOption[]>> {
  return get<ApiOption[]>({
    url: '/user/info/department/name',
    data: () => {
      return {}
    },
  }).then(readApiOptionResponse)
}

export function getUserInfo(data: UserDirectoryQuery): Promise<Response<UserDirectoryRow[]>> {
  return get<UserDirectoryRow[]>({
    url: '/user/info',
    data: () => {
      return data
    },
  })
}

export function postUserInfo(data: UserInfoCreate): Promise<Response<UserSavedRecord>> {
  return post<UserSavedRecord>({
    url: '/user/info',
    data: () => {
      return data
    },
  }).then(userNamesChanged)
}

export function registerUser(data: UserRegisterPayload): Promise<Response<UserSavedRecord>> {
  return post<UserSavedRecord>({
    url: '/user/info/register',
    data: () => {
      return data
    },
  }).then(userNamesChanged)
}

export function putUserInfo(data: UserInfoUpdate): Promise<Response<UserSavedRecord>> {
  return put<UserSavedRecord>({
    url: '/user/info',
    data: () => {
      return data
    },
  }).then(userNamesChanged)
}

export function putUserApiKey(data: Record<string, never>): Promise<Response<UserApiKey>> {
  return put<UserApiKey>({
    url: '/user/info/api-key',
    data: () => {
      return data
    },
  })
}

export function getCurrentUserAccess(token: string): Promise<Response<PersonalAccess>> {
  return get<PersonalAccess>({ url: '/user/info/access', data: () => ({}), headers: { Authorization: token } })
}

export function getCurrentUserApiKey(token?: string): Promise<Response<UserApiKey>> {
  return get<UserApiKey>({
    url: '/user/info/api-key',
    ...(token ? { headers: { Authorization: token } } : {}),
    data: () => {
      return {}
    },
  })
}

export function deleteUserInfo(id: number | string | string[] | number[]): Promise<Response<null>> {
  return deleted<null>({
    url: '/user/info',
    data: () => {
      return {
        id: id,
      }
    },
  }).then(userNamesChanged)
}

export function postUserPassword(data: UserPasswordPayload): Promise<Response<null>> {
  return put<null>({
    url: '/user/info/password',
    data: () => {
      return data
    },
  })
}

export function resetUserPassword(data: { id: number | string }): Promise<Response<null>> {
  return put<null>({
    url: '/user/info/reset-password',
    data: () => data,
  })
}

export function resetOwnPassword(): Promise<Response<null>> {
  return put<null>({ url: '/user/info/reset-own-password', data: () => ({}) })
}

export function resetUserApiKey(data: { id: number | string }): Promise<Response<null>> {
  return put<null>({
    url: '/user/info/reset-api-key',
    data: () => data,
  })
}

export function getUserConfig(key?: undefined, context?: UserConfigRequestContext): Promise<Response<UserConfigItem[]>>
export function getUserConfig(key: string, context?: UserConfigRequestContext): Promise<Response<UserConfigItem | null>>
export function getUserConfig(key?: string, context?: UserConfigRequestContext): Promise<Response<UserConfigItem[] | UserConfigItem | null>> {
  return get<UserConfigItem[] | UserConfigItem | null>({
    url: '/user/info/config',
    data: () => key === undefined ? {} : { key },
    ...(context ? { headers: { Authorization: context.token } } : {}),
  })
}

export function updateUserConfig(data: UserConfigUpdate, context?: UserConfigRequestContext): Promise<UserConfigUpdateResponse> {
  return put<UserConfigItem[], UserConfigUpdateResponse>({ url: '/user/info/config', data: () => data,
    ...(context ? { headers: { Authorization: context.token } } : {}),
  })
}

export function clearUserConfig(data: { key: string }): Promise<Response<UserConfigClearResult>> {
  return deleted<UserConfigClearResult>({
    url: '/user/info/config',
    data: () => data,
  })
}
