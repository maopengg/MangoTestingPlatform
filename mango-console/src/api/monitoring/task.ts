import { deleted, get, post, put } from '@/api/http'
import request from '@/api/axios.config'
import type { Response } from '@/api/http'
import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { NoticeGroupRecord } from '@/api/system/resources/notice-group'
import type { UserReference } from '@/api/user/profile-types'
import type { AxiosResponse } from 'axios'

export interface MonitoringTaskConfiguration {
  project_product: number
  name: string
  description: string | null
  test_env: number | null
  is_notice: 0 | 1
  notice_group: number | null
}
export interface MonitoringTaskCreate extends MonitoringTaskConfiguration { script_content: string }
export type MonitoringTaskUpdate = Partial<MonitoringTaskConfiguration> & {
  id: number
  script_content?: string
}

export interface MonitoringTaskQuery { page: number; pageSize: number; name?: string; project_product?: number }

export interface MonitoringTaskRecord {
  id: number
  name: string
  description: string | null
  project_product: ProductCatalogRecord
  test_env: number | null
  test_env_display: string | null
  is_notice: 0 | 1
  notice_group: NoticeGroupRecord | null
  status: number
  status_display: string
  script_content: string
  script_path: string | null
  log_path: string | null
  pid: number | null
  exit_code: number | null
  started_at: string | null
  stopped_at: string | null
  create_time: string
  update_time: string
  update_user: UserReference | null
}

export type MonitoringTaskWriteResult = Omit<
  MonitoringTaskRecord,
  'project_product' | 'notice_group' | 'update_user' | 'script_content' | 'status_display' | 'test_env_display'
> & { project_product: number; notice_group: number | null; update_user: number | null }

export function getMonitoringTask(data: MonitoringTaskQuery): Promise<Response<MonitoringTaskRecord[]>> {
  return get<MonitoringTaskRecord[]>({
    url: 'monitoring/task',
    data: () => {
      return data
    },
  })
}

export function postMonitoringTask(data: MonitoringTaskCreate): Promise<Response<MonitoringTaskWriteResult>> {
  return post<MonitoringTaskWriteResult>({
    url: 'monitoring/task',
    data: () => {
      return data
    },
  })
}

export function putMonitoringTask(data: MonitoringTaskUpdate): Promise<Response<MonitoringTaskWriteResult>> {
  return put<MonitoringTaskWriteResult>({
    url: 'monitoring/task',
    data: () => {
      return data
    },
  })
}

export function deleteMonitoringTask(id: number | string[] | number[]): Promise<Response<null>> {
  return deleted<null>({
    url: 'monitoring/task',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function postMonitoringTaskStart(id: number): Promise<Response<MonitoringTaskWriteResult>> {
  return post<MonitoringTaskWriteResult>({
    url: 'monitoring/task/start',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function postMonitoringTaskStop(id: number): Promise<Response<MonitoringTaskWriteResult>> {
  return post<MonitoringTaskWriteResult>({
    url: 'monitoring/task/stop',
    data: () => {
      return {
        id: id,
      }
    },
  })
}

export function getMonitoringTaskLogs(id: number, limit = 200): Promise<Response<string[]>> {
  return get<string[]>({
    url: 'monitoring/task/logs',
    data: () => {
      return {
        id: id,
        limit: limit,
      }
    },
  })
}

export function downloadMonitoringTaskLog(id: number): Promise<AxiosResponse<Blob>> {
  return request.get<Blob>('monitoring/task/download/log', {
    params: { id },
    responseType: 'blob',
  })
}

export function getMonitoringTaskDetail(id: number): Promise<Response<MonitoringTaskRecord | null>> {
  return get<MonitoringTaskRecord[]>({
    url: 'monitoring/task',
    data: () => {
      return {
        id: id,
      }
    },
  }).then((res) => {
    // 从列表中找到对应 id 的任务
    if (res.data && Array.isArray(res.data)) {
      const task = res.data.find(item => item !== null && typeof item === 'object' && 'id' in item && item.id === id)
      return {
        ...res,
        data: task || null,
      }
    }
    return { ...res, data: res.data }
  })
}
