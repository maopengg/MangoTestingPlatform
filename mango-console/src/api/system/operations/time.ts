import { type ApiOption, readApiOptionResponse } from '@/api/option-response'
import { deleted, get, post, put, type Response } from '@/api/http'
import type { UserSavedRecord } from '@/api/user/profile-types'

export interface SystemTimeQuery {
  id?: number | string
  id__in?: string
  name?: number | string
  update_user__in?: string | number
  page?: number
  pageSize?: number
}

export interface SystemTimeCreate {
  name: string
  cron: string
}

export type SystemTimeUpdate = Partial<SystemTimeCreate> & { id: number | string }

export interface SystemTimeSaved extends SystemTimeCreate {
  id: number
  create_time: string
  update_time: string
  update_user: number | null
}

export interface SystemTimeRecord extends Omit<SystemTimeSaved, 'update_user'> {
  update_user: UserSavedRecord | null
}

export function getSystemTime(data: SystemTimeQuery): Promise<Response<SystemTimeRecord[]>> {
  return get<SystemTimeRecord[]>({
    url: 'system/time',
    data: () => {
      return data
    },
  })
}

export function postSystemTime(data: SystemTimeCreate): Promise<Response<SystemTimeSaved>> {
  return post<SystemTimeSaved>({
    url: 'system/time',
    data: () => {
      return data
    },
  })
}

export function putSystemTime(data: SystemTimeUpdate): Promise<Response<SystemTimeSaved>> {
  return put<SystemTimeSaved>({
    url: 'system/time',
    data: () => {
      return data
    },
  })
}

export function deleteSystemTime(id: number | string | string[] | number[]): Promise<Response<null>> {
  return deleted<null>({
    url: 'system/time',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function getSystemTimingList(): Promise<Response<ApiOption[]>> {
  return get<ApiOption[]>({
    url: 'system/time/name',
    data: () => {
      return {}
    },
  }).then(readApiOptionResponse)
}
