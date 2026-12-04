import { post, type Response } from '@/api/http'
import type { DataFactoryObject, DataFactoryValue } from './types'

export interface DataSourceOperationPayload {
  action?: 'execute'
  project_product_id: number | string
  datasource_alias_id: number | string
  test_env: number | string
  operation_config: string | Record<string, unknown>
  confirm_write?: boolean
  request_id?: string
  source_context?: DataFactoryObject
}

export interface DataSourceConnectionTestPayload {
  action: 'test_connection'
  data_source_id: number | string
  target?: { database_name: string; schema_name: string; redis_db: number | null }
}

export interface LogicalDataSourceConnectionTestPayload {
  action: 'test_connection'
  datasource_alias_id: number | string
  project_product_id: number | string
  test_env: number | string
}

export type DataSourceExecutionPayload =
  | DataSourceOperationPayload
  | DataSourceConnectionTestPayload
  | LogicalDataSourceConnectionTestPayload

export interface DataSourceConnectionDiagnosis {
  action: 'test_connection'
  data_source_id: number
  source_category: number
  source_type: number
  name: string
  alias: string
  display_name: string
  host: string
  port: number
  connected: boolean
  checks: Array<{ key: string; name: string; status: 'passed' | 'failed' | 'skipped'; message: string }>
  error: string | null
  details: DataFactoryObject
}

export interface DataSourceOperationResult {
  action: 'execute'
  execution_type: 'query' | 'write'
  result: DataFactoryValue
  columns?: string[]
  rows?: DataFactoryValue[]
  row_count?: number
  affected_rows?: number
  truncated?: boolean
  datasource_alias_id: number
  datasource_type: number
  test_env: number
  duration_ms: number | null
  sql_execution_id: number
  is_slow: boolean
}

export interface LogicalDataSourceQuery {
  datasource_alias_id: number
  project_product_id: number | string
  test_env: number
  sql: string
}

export interface LogicalDataSourceQueryResult {
  columns: string[]
  rows: DataFactoryValue[][]
  row_count: number
  truncated: boolean
  sql_execution_id: number
}

export function postDataSourceExecution(
  data: DataSourceConnectionTestPayload | LogicalDataSourceConnectionTestPayload
): Promise<Response<DataSourceConnectionDiagnosis>>
export function postDataSourceExecution(
  data: DataSourceOperationPayload
): Promise<Response<DataSourceOperationResult>>
export function postDataSourceExecution(data: DataSourceExecutionPayload) {
  return post<DataSourceOperationResult | DataSourceConnectionDiagnosis>({
    url: '/data-factory/data-source/execute',
    data: () => data,
    silentError: true,
  })
}
export function queryLogicalDataSource(data: LogicalDataSourceQuery) {
  return post<LogicalDataSourceQueryResult>({url: '/data-factory/data-source/query', data: () => data})
}
