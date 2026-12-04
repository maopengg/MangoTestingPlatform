import type { JsonObject } from '@/types/apitest/case'

export interface ApiCaseStepDebugRequest {
  case_id: number | string
  case_detailed_id: number | string
  test_env: number | string
  context_id?: string | null
}

export interface ApiCaseStepDebugResult {
  context_id?: string
  snapshot_id?: string | null
  parent_snapshot_id?: string | null
  context_source?: string
  restored_from_step_id?: number | null
  restored_from_step_name?: string | null
  restored_cache_keys?: string[]
  restored_data_factory_cache_keys?: string[]
  run_result: {
    id: number
    name: string
    project_product_name: string
    status: number
    main_status: number | null
    recovery_status: number | null
    recovery_errors: string[]
    infrastructure_blocked: boolean
    execution_finalized: boolean
    callback_results: JsonObject[]
    resource_cleanup_results: JsonObject[]
    error_message: string | null
    test_time: string | null
    test_env: number
    user_id: number
    trace_id: string | null
    execution_context_id: string | null
    case_revision_id: number | null
    case_revision_no: number | null
    case_release_id: number | null
    version_label: string | null
    config_checksum: string | null
    steps: JsonObject[]
  }
}
