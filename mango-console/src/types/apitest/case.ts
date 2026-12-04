
export type JsonPrimitive = string | number | boolean | null
export type JsonValue = JsonPrimitive | JsonObject | JsonValue[]
export interface JsonObject {
  [key: string]: JsonValue
}

export interface ApiKeyValueItem {
  key: string
  value: string
  datasource_alias?: number | null
  test_envs?: number[]
}

export interface ApiParametrizeItem {
  key: string
  value: string | null
}

export interface ApiParametrizeSuite {
  name: string
  parametrize: ApiParametrizeItem[]
}

export interface ApiCaseConfigurationSummary {
  id: number
  name: string
  sql_count: number
  data_factory_count: number
  has_sql: boolean
  has_data_factory: boolean
  publication_status?: 'unpublished' | 'prepublished' | 'published'
  revision_id?: number | null
  test_point_scene_count?: number
  parametrize_count?: number
  test_point_count?: number
}

export interface ApiCaseConfigurationSummaryBatch {
  test_point_counting_enabled: boolean
  items: ApiCaseConfigurationSummary[]
}

export interface ApiCaseConfigurationItem {
  kind: 'sql' | 'data_factory'
  location: string
  enabled: boolean | null
  configuration: Record<string, unknown> & {
    test_envs?: Array<number | string> | null
    global_variable_id?: number
  }
}

export interface ApiCaseConfigurationDetails extends ApiCaseConfigurationSummary {
  items: ApiCaseConfigurationItem[]
}
