import type { DataFactorySqlExecution, DataFactoryStorageSnapshot, DataFactoryResourceCleanup, DataFactoryCleanupHistoryEntry } from '@/api/data-factory/types'

export type JsonValue =
  | string
  | number
  | boolean
  | null
  | JsonValue[]
  | { [key: string]: JsonValue }
export interface SourceInfo {
  source_type_name?: string
  executor_name?: string
  executor_username?: string
  case_owner_name?: string
  case_owner_username?: string
  case_name?: string
  case_id?: number
  scenario_id?: number
  template_id?: number
  source_id?: number | string
  ui_module_name?: string
  api_info_name?: string
  api_info_url?: string
  api_info_method_name?: string
  scenario_name?: string
  template_name?: string
}
export interface ExecutionRecord {
  id: number
  execution_no: string
  status: number
  cleanup_status: number
  stage: number
  source_info?: SourceInfo | null
  source_display?: string
  error_message?: string | null
  project_product?: { id: number; name?: string }
  module?: { id: number; name?: string; full_path?: string } | null
}
export type SqlRecord = Pick<DataFactorySqlExecution, 'id' | 'source_stage' | 'status' | 'sql_text' | 'duration_ms' | 'is_slow' | 'affected_rows' | 'error_message' | 'result_preview'>
export interface ExecutionItem {
  id: number
  alias: string
  cleanup_status: number
  cleanup_error?: string | null
  cleanup_order?: number
  primary_value?: JsonValue
  data?: JsonValue
  storage_snapshot?: DataFactoryStorageSnapshot
  sql_executions?: SqlRecord[]
  cleanup_resources?: DataFactoryResourceCleanup
}
export interface ExecutionDetail {
  execution: ExecutionRecord
  items?: ExecutionItem[]
  context?: JsonValue
  sql_executions?: SqlRecord[]
  cleanup_history?: {
    items: DataFactoryCleanupHistoryEntry[]
    count: number
    page: number
    page_size: number
  }
}
export interface CleanupResponse {
  fail?: number
  message?: string
}
export interface DetailHandle {
  open(record: ExecutionRecord): void
  close(): void
  refreshFor(id: number): void
}
