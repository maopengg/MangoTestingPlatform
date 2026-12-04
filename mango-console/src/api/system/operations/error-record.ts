import { get } from '@/api/http'

export interface SystemErrorRecordQuery {
  category?: 'system_error_event' | 'schedule_fire'
  source?: string
  keyword?: string
  page?: number
  pageSize?: number
}

interface SystemErrorRecordBase {
  time: string | null
  event_source: string
  source_name: string
  object_id: number | string
  title: string
  message: string
  status_name: string
  link?: string | null
  log_query?: string
}

export type SystemErrorRecord = SystemErrorRecordBase & (
  | { source: 'schedule_fire'; status: number }
  | {
    source: 'system_error_event'
    status: 'success' | 'warning' | 'error'
    count: number
    exception_type: string
    service_name?: string
    traceback?: string | null
  }
)

export interface FrontendErrorReport {
  operation: string
  exception_type: string
  message: string
  traceback?: string | null
}

export function getSystemErrorRecordList(data: SystemErrorRecordQuery) {
  return get<SystemErrorRecord[]>({
    url: 'system/runtime/recent-errors',
    data: () => data,
  })
}
