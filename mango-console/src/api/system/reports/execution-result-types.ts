import type { ApiOption } from '@/api/option-response'
import type { JsonObject, JsonValue } from '@/types/apitest/case'

export interface EditingConfigurationMap {
  step_ids: Record<string, string>
  parameter_ids: Record<string, string>
}

export interface ExecutionResultSummary {
  migration_legacy?: boolean
  editing_configuration_map?: EditingConfigurationMap
  id: number | string
  source_type: string
  source_type_name: string
  target_type: string
  target_type_name: string
  target_id: number | string
  test_suite: number | string | null
  test_suite_detail: number | string | null
  revision_id: number | string | null
  release_id: number | string | null
  version_label?: string
  test_env: number | null
  test_env_name: string
  status: number | null
  status_name: string
  error_message: string | null
  duration: number | null
  attempt_no: number
  is_latest: boolean
  result_size: number
  has_result_data: boolean
  result_cleaned: boolean
  trigger_user: number | null
  trigger_user_name: string
  trace_id: string | null
  task_id: string | null
  create_time: string | null
  update_time: string | null
  label: string
}

export interface ExecutionResultDetail extends ExecutionResultSummary {
  result_compression: 'gzip' | null
  result_data: JsonValue
  result_too_large: boolean
  download_url: string | null
  source_snapshot?: JsonObject | null
}

export interface ExecutionResultAdminConfig {
  retention_days: number
  cutoff_time: string
  total_count: number
  available_count: number
  expired_pending_count: number
  cleaned_count: number
  available_result_size: number
  source_type_options: ApiOption[]
  target_type_options: ApiOption[]
  status_options: ApiOption[]
  test_env_options: ApiOption[]
  result_state_options: ApiOption[]
  is_latest_options: ApiOption[]
  cleanup_job_name: string | null
  cleanup_description: string | null
  cleanup_cron: string | null
  next_cleanup_at: string | null
}

export interface ExecutionResultCleanupResult {
  retention_days: number
  updated_count: number
  linked_deleted_file_count: number
  linked_failed_file_count: number
  deleted_file_count: number
  failed_file_count: number
  storage_scan_failed: boolean
}
