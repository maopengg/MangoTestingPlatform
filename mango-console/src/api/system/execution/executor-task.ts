import { get, post } from '@/api/http'
import type { JsonObject, JsonValue } from '@/types/apitest/case'

export interface ExecutorTaskRecord {
  task_id: number | string
  task_type: string
  status: string
  terminal: boolean
  executor_mode: string
  executor_username: string | null
  executor_connection_id: string | null
  business_type: string
  business_id: number | string | null
  workspace_id: string | null
  progress: JsonObject | JsonValue[]
  result: JsonObject | JsonValue[] | null
  error_code: string | null
  error_message: string | null
  cancel_requested: boolean
  retry_count: number
  create_time: string
  update_time: string
  started_at: string | null
  finished_at: string | null
  schedule_deadline: string | null
  expired_at: string
}

export interface ActiveExecutorTaskQuery {
  business_type?: string
  business_id?: number | string
}

export function getExecutorTask(taskId: number | string, silentError = false) {
  return get<ExecutorTaskRecord>({
    url: '/system/executor/task',
    data: () => ({ task_id: taskId }),
    silentError,
  })
}

export function getActiveExecutorTasks(
  data: ActiveExecutorTaskQuery = {},
  silentError = false,
) {
  return get<ExecutorTaskRecord[]>({
    url: '/system/executor/task/active',
    data: () => data,
    silentError,
  })
}

export function postCancelExecutorTask(taskId: number | string) {
  return post<ExecutorTaskRecord>({
    url: '/system/executor/task/cancel',
    data: () => ({ task_id: taskId }),
  })
}
