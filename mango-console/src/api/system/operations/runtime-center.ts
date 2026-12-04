import { get } from '@/api/http'
import type { JsonObject } from '@/types/apitest/case'

export interface RuntimeSummary {
  healthy_service_count: number
  total_service_count: number
  api_worker_count: number
  api_worker_desired_count: number
  api_worker_thread_pool_size: number
  api_total_concurrency: number
  pending_task_count: number
  recent_error_count: number
}

interface RuntimeServiceStatus {
  service_name: string
  status: 'online' | 'stale' | 'offline' | 'error'
  status_name: string
  last_seen_at: string | null
}

interface RuntimeServiceInstance extends RuntimeServiceStatus {
  id: number
  instance_name: string
  host_name: string | null
  pod_name: string | null
  process_id: number | null
  raw_status: number
  age_seconds: number | null
  metadata: JsonObject
  log_query: string
}

export interface RuntimeServiceGroup extends RuntimeServiceStatus {
  id: string
  online_count: number
  stale_count: number
  instance_count: number
  instances: RuntimeServiceInstance[]
  metadata: JsonObject
  log_query: string
}

type VisibleRuntimeServiceGroup = Omit<RuntimeServiceGroup, 'instances' | 'metadata' | 'log_query'> &
  Partial<Pick<RuntimeServiceGroup, 'instances' | 'metadata' | 'log_query'>>

interface RuntimeQueueCounts {
  pending: number
  running: number
}

interface RuntimeQueues {
  api: RuntimeQueueCounts
  ui: RuntimeQueueCounts
  pytest: RuntimeQueueCounts
  schedule_fire: RuntimeQueueCounts
  executor_task: RuntimeQueueCounts & {
    success: number
    failed: number
    timeout: number
    interrupted: number
  }
}

export interface RuntimeDiagnostic {
  key: string
  title: string
  status: string
  status_name: string
  message: string
}

interface RuntimeDiagnosticRecord extends RuntimeDiagnostic {
  suggestion: string
}

export interface RuntimeOverview {
  summary: RuntimeSummary
  services: VisibleRuntimeServiceGroup[]
  queues: RuntimeQueues | Record<string, never>
  diagnostics: RuntimeDiagnosticRecord[]
}

export function getRuntimeOverview() {
  return get<RuntimeOverview>({
    url: 'system/runtime/overview',
    data: () => ({}),
  })
}

export function getRuntimeServices() {
  return get<RuntimeServiceGroup[]>({
    url: 'system/runtime/services',
    data: () => ({}),
  })
}

export function getRuntimeQueues() {
  return get<RuntimeQueues>({
    url: 'system/runtime/queues',
    data: () => ({}),
  })
}

export function getRuntimeDiagnostics() {
  return get<RuntimeDiagnosticRecord[]>({
    url: 'system/runtime/diagnostics',
    data: () => ({}),
  })
}
