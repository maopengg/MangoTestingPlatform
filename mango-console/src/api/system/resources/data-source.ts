import { deleted, get, post, put } from '@/api/http'
import type { LogicalDataSourceQueryResult } from '@/api/data-factory/data-source-execution'
import type { UserReference } from '@/api/user/profile-types'

type SourceId = number | string

export interface DataSourceQuery {
  id?: SourceId
  display_name?: string
  source_category?: number
  db_type?: number | null
  page?: number
  pageSize?: number
}

export interface SourceExtraConfig {
  ssl?: boolean
  scheme?: 'http' | 'https'
  path_prefix?: string
  verify_certs?: boolean
}

export interface DataSourceCreate {
  display_name: string
  source_category?: number
  db_type?: number
  host?: string
  port?: number | string
  file_path?: string
  user?: string
  password?: string
  extra_config?: SourceExtraConfig
}

export type DataSourceUpdate = Partial<DataSourceCreate> & { id: SourceId }

export interface DataSourceSaved extends Omit<Required<DataSourceCreate>, 'password' | 'port'> {
  id: number
  port: number
  update_user: number | null
  create_time: string
  update_time: string
}

export interface DataSourceRecord extends Omit<DataSourceSaved, 'update_user'> {
  update_user: UserReference | null
  capabilities: { sql: boolean; key_value: boolean; search: boolean }
}

export interface SourceBinding {
  id: number
  datasource_alias_id: number
  datasource_alias__name: string
  datasource_alias__project_product_id: number
  datasource_alias__project_product__name: string
  datasource_alias__project_product__project__name: string
  environment: number
  database_name: string
  schema_name: string
  redis_db: number | null
  db_c_status: number
  db_rud_status: number
}

export interface DiscoveredDatabase { name: string }

interface DataSourceDiscoveryQuery {
  data_source_id: SourceId
  refresh?: boolean
  database_name?: string
}

interface DataSourceDatabaseQuery {
  data_source_id: SourceId
  database_name: string
  sql: string
}

interface DataSourceAliasSuggestion {
  alias: string
  reason: string
  confidence: 'high' | 'medium' | 'low'
  metadata_available: boolean
}

export function getSystemDataSource(data: DataSourceQuery) {
  return get<DataSourceRecord[]>({ url: '/system/data-source', data: () => data })
}

export function postSystemDataSource(data: DataSourceCreate) {
  return post<DataSourceSaved>({ url: '/system/data-source', data: () => data })
}

export function putSystemDataSource(data: DataSourceUpdate) {
  return put<DataSourceSaved>({ url: '/system/data-source', data: () => data })
}

export function deleteSystemDataSource(id: number | string[] | number[]) {
  return deleted<null>({ url: '/system/data-source', data: () => ({ id }) })
}

export function getDataSourceDatabases(data: DataSourceDiscoveryQuery) {
  return get<DiscoveredDatabase[]>({ url: '/system/data-source/databases', data: () => data })
}
export function queryDataSourceDatabase(data: DataSourceDatabaseQuery) {
  return post<LogicalDataSourceQueryResult>({ url: '/system/data-source/query', data: () => data })
}
export function getDataSourceBindings(data: { data_source_id: SourceId }) {
  return get<SourceBinding[]>({ url: '/system/data-source/bindings', data: () => data })
}
export function getDataSourceSchemas(data: DataSourceDiscoveryQuery) {
  return get<DiscoveredDatabase[]>({ url: '/system/data-source/schemas', data: () => data })
}
export function suggestDataSourceAlias(data: { data_source_id: SourceId; name?: string }) {
  return post<DataSourceAliasSuggestion>({ url: '/system/data-source/suggest-alias', data: () => data })
}
