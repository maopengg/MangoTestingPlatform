import { get } from '@/api/http'
import type { JsonValue } from '@/types/apitest/case'

type AuditId = number | string

export interface SqlExecutionApiRecord {
  id: AuditId
  request_id: string
  create_time: string
  update_time: string
  source_type: string
  source_id: AuditId | null
  source_stage: string
  source_detail: JsonValue
  project_product: AuditId | null
  project_product_name?: string | null
  test_env: number | null
  test_env_name: string | number
  datasource_type: number | null
  datasource_type_name: string
  datasource_alias: AuditId | null
  datasource_alias_name?: string | null
  database: AuditId | null
  database_name: string
  sql_text: string
  sql_parameters: JsonValue
  sql_fingerprint: string
  status: string
  duration_ms: string | number | null
  row_count: number
  affected_rows: number
  result_preview: string
  result_truncated: boolean
  error_message: string | null
  slow_threshold_ms: number
  is_slow: boolean
}

export interface SqlExecutionOption<Value extends string | number | boolean = string | number | boolean> {
  value: Value
  label: string
}

export interface SqlExecutionApiOptions {
  datasource_type_options: SqlExecutionOption<number | 'unrecorded'>[]
  project_product_options: SqlExecutionOption<AuditId>[]
  source_type_options: SqlExecutionOption<string>[]
  source_stage_options: SqlExecutionOption<string>[]
  environment_options: SqlExecutionOption<number>[]
  datasource_alias_options: SqlExecutionOption<AuditId>[]
  status_options: SqlExecutionOption<string>[]
  slow_options: SqlExecutionOption<boolean>[]
}

export interface SqlExecutionQuery {
  case_id?: number | string
  case_detail_id?: number | string
  test_suite_id?: number | string
  operation?: string
  id?: number | string
  id__in?: string
  source_type?: string
  source_type__in?: string
  source_id?: number | string
  source_id__in?: string
  source_stage?: string
  source_stage__in?: string
  project_product_id?: number | string
  project_product_id__in?: string
  test_env?: number | string
  test_env__in?: string
  datasource_alias_id?: number | string
  datasource_alias_id__in?: string
  datasource_type?: number | string
  datasource_type__in?: string
  database_id?: number | string
  database_id__in?: string
  status?: string
  status__in?: string
  is_slow?: boolean | string
  is_slow__in?: string
  duration_min?: number | string
  duration_max?: number | string
  sql_keyword?: string
  create_time_start?: string
  create_time_end?: string
  page?: number
  pageSize?: number
}

export function getSqlExecutionList(data: SqlExecutionQuery) {
  return get<SqlExecutionApiRecord[]>({
    url: 'system/sql-execution',
    data: () => data,
  })
}

export function getSqlExecutionOptions() {
  return get<SqlExecutionApiOptions>({
    url: 'system/sql-execution/options',
    data: () => ({}),
  })
}
