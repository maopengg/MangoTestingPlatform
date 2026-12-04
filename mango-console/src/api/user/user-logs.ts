import { get } from '@/api/http'
import type { UserSavedRecord } from './profile-types'

export interface UserLogQuery {
  user__in?: string
  source_type__in?: string
  method__in?: string
  url?: string
  request_data?: string
  response_data?: string
  page?: number
  pageSize?: number
}

export interface UserLogApiRecord {
  id: number | string
  user: UserSavedRecord | null
  source_type: string | null
  create_time: string
  ip: string | null
  url: string | null
  method: string | null
  status_code: string | null
  request_data: string | null
  response_data: string | null
}

export function getUserLogs(data: UserLogQuery) {
  return get<UserLogApiRecord[]>({
    url: '/user/user/logs',
    data: () => {
      return data
    },
  })
}
