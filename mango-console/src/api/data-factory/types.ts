import type { JsonObject, JsonValue } from '@/types/apitest/case'
import type { DataFactoryAnyFieldOverrides, DataFactoryFieldOverrides, DataFactoryOutputConfig } from '@/types/data-factory'
import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'
import type { ModuleListRecord } from '@/api/system/projects/module-types'
import type { UserReference } from '@/api/user/profile-types'

export type DataFactoryId = number | string
export type DataFactoryObject = Record<string, unknown>
export type DataFactoryValue = JsonValue
export interface DataFactoryPageQuery {
  id?: DataFactoryId
  id__in?: string
  page?: number
  pageSize?: number
}
interface AssetQuery extends DataFactoryPageQuery {
  name?: string
  project_product?: DataFactoryId | null
  module?: DataFactoryId | null
  module__in?: string
  status?: number
  status__in?: string
  update_user__in?: string
}
interface AuditFields {
  id: number
  create_time: string
  update_time: string
}

export interface DataFactoryDatasourceAliasQuery extends AssetQuery {
  source_category?: number
  db_type?: number
  db_type__in?: string
}
export interface DataFactoryDatasourceAliasPayload {
  project_product: DataFactoryId | null
  name: string
  source_category?: number
  db_type: number | null
  description?: string | null
  status?: number
}
export type DataFactoryDatasourceAliasUpdate = Partial<DataFactoryDatasourceAliasPayload> & { id: DataFactoryId }
export interface DataFactoryDatasourceAliasSaved extends AuditFields, Required<DataFactoryDatasourceAliasPayload> {
  update_user: number | null
  db_type: number
}
export interface DataFactoryDatasourceAliasRecord extends Omit<DataFactoryDatasourceAliasSaved, 'project_product' | 'update_user'> {
  project_product: ProductCatalogRecord
  update_user: UserReference | null
}

export interface DataFactoryDatasourceBindingQuery extends DataFactoryPageQuery {
  datasource_alias?: DataFactoryId
  environment?: number
  database?: DataFactoryId
}
export interface DataFactoryDatasourceBindingPayload {
  datasource_alias: DataFactoryId | null
  environment: DataFactoryId | null
  data_source?: DataFactoryId | null
  database?: DataFactoryId
  database_name?: string
  schema_name?: string
  redis_db?: number | null
  description?: string | null
  db_c_status?: number
  db_rud_status?: number
}
export type DataFactoryDatasourceBindingUpdate = Partial<DataFactoryDatasourceBindingPayload> & { id: DataFactoryId }
export interface DataFactoryDatasourceBindingSaved extends AuditFields, Required<Omit<DataFactoryDatasourceBindingPayload, 'data_source'>> {
  update_user: number | null
  environment: number
}
export interface DataFactoryDataSourceRecord {
  id: number
  source_category: number
  db_type: number
  display_name: string
  host: string
  port: number
  user: string
  extra_config: DataFactoryObject
}
export interface DataFactoryDatasourceBindingRecord extends Omit<DataFactoryDatasourceBindingSaved, 'datasource_alias' | 'database' | 'update_user'> {
  datasource_alias: DataFactoryDatasourceAliasRecord
  database: DataFactoryDataSourceRecord
  data_source: DataFactoryDataSourceRecord
  update_user: UserReference | null
}

export interface DataFactoryEntityQuery extends AssetQuery {
  table_name?: string
  datasource_alias?: DataFactoryId | null
  datasource_alias__in?: string
}
export interface DataFactoryEntityPayload {
  name: string
  project_product: DataFactoryId | null
  module: DataFactoryId | null
  datasource_alias: DataFactoryId | null
  description?: string | null
  table_name: string
  schema_name?: string
  primary_key?: string
  unique_key?: string | null
  cleanup_order?: number
  status?: number
  create_type?: number
  delete_type?: number
}
export type DataFactoryEntityUpdate = Partial<DataFactoryEntityPayload> & { id: DataFactoryId }
export interface DataFactoryEntitySaved extends AuditFields, Omit<Required<DataFactoryEntityPayload>, 'module' | 'datasource_alias' | 'table_name'> {
  module: DataFactoryId | null
  datasource_alias: DataFactoryId | null
  table_name: string | null
  update_user: number | null
  status_change_source: number
  status_change_reason_code: string
  status_change_reason: string
  status_changed_at: string | null
  status_changed_by: number | null
  status_change_reference_type: string | null
  status_change_reference_id: DataFactoryId | null
}
export interface DataFactoryEntityRecord extends Omit<DataFactoryEntitySaved, 'project_product' | 'module' | 'datasource_alias' | 'update_user' | 'status_changed_by'> {
  project_product: ProductCatalogRecord
  module: ModuleListRecord | null
  datasource_alias: DataFactoryDatasourceAliasRecord | null
  update_user: UserReference | null
  status_changed_by: UserReference | null
}
export interface DataFactoryEntityStatusPayload {
  id: DataFactoryId
  status: number
}
export interface DataFactoryEntityStatusResult extends DataFactoryEntitySaved {
  template_revalidation: {
    restored_count: number
    failed_count: number
    failed_templates: Array<{ id: DataFactoryId; name: string; error?: string }>
  }
}
export interface DataFactoryEntityStatusLogQuery extends DataFactoryPageQuery { entity_id: DataFactoryId }
export interface DataFactoryEntityStatusLogRecord {
  id: number
  entity: DataFactoryId | null
  from_status: number
  to_status: number
  from_status_name: string
  to_status_name: string
  source: number
  source_name: string
  reason_code: string
  reason: string
  operator: UserReference | null
  source_record_type: string | null
  source_record_id: DataFactoryId | null
  context: DataFactoryObject
  create_time: string
}

export interface DataFactoryFieldQuery extends DataFactoryPageQuery { entity?: DataFactoryId }
export interface DataFactoryFieldRule {
  id?: DataFactoryId | null
  name: string
  label?: string | null
  db_type?: string
  platform_type?: string
  nullable?: boolean
  primary_key?: boolean
  autoincrement?: boolean
  max_length?: number | null
  enum_values?: JsonValue[]
  generator_type?: number
  generator_config?: object
  sort?: number
}
export interface DataFactoryFieldSaved extends AuditFields, Required<Omit<DataFactoryFieldRule, 'id'>> {
  entity: DataFactoryId | null
  update_user: number | null
}
export interface DataFactoryFieldRecord extends Omit<DataFactoryFieldSaved, 'entity' | 'update_user'> {
  entity: DataFactoryEntityRecord
  update_user: UserReference | null
}
export interface DataFactoryFieldBatchSavePayload {
  entity_id: DataFactoryId
  fields: DataFactoryFieldRule[]
  replace?: boolean
}
export interface DataFactoryFieldPreviewPayload {
  entity_id?: DataFactoryId | null
  fields: DataFactoryFieldRule[]
  context?: DataFactoryObject
  test_env?: DataFactoryId | null
}
export interface DataFactoryPreviewField {
  name: string
  value: DataFactoryValue
  valid: boolean
  message: string
  label?: string | null
  platform_type?: string
  nullable?: boolean
  primary_key?: boolean
  generator_type?: number
  generator_config?: DataFactoryObject
  deferred?: boolean
}
export interface DataFactoryFieldPreviewResult {
  payload: DataFactoryObject
  fields: DataFactoryPreviewField[]
}

export interface DataFactoryDiscoverTablesPayload {
  datasource_alias_id: DataFactoryId | null
  project_product?: DataFactoryId | null
  test_env?: DataFactoryId | null
  test_object_id?: DataFactoryId
  schema_name?: string
  refresh?: boolean
}
export interface DataFactoryDiscoverTablePayload extends DataFactoryDiscoverTablesPayload {
  table_name: string
}
export interface DataFactoryDiscoverTableItem {
  name: string
  schema_name?: string
  comment: string
}
export interface DataFactoryDiscoverTableColumn extends Omit<DataFactoryFieldRule, 'id' | 'generator_config'> {
  generator_config?: DataFactoryObject
  default?: DataFactoryValue
  unique?: boolean
  recommend?: { generator_type: number; generator_config: DataFactoryObject }
}
export interface DataFactoryDiscoverTableSchema {
  table: string
  schema_name: string
  table_comment: string
  primary_keys: string[]
  indexes?: Array<{ name: string; column_names?: string[]; unique?: boolean }>
  foreign_keys?: Array<{ constrained_columns?: string[]; referred_table: string; referred_columns?: string[] }>
  columns: DataFactoryDiscoverTableColumn[]
}
export interface DataFactoryBatchGeneratePayload {
  project_product: DataFactoryId | null
  module: DataFactoryId | null
  datasource_alias: DataFactoryId | null
  test_env: DataFactoryId | null
  tables: Array<{ table_name: string; schema_name?: string; name?: string }>
  sync_fields?: boolean
  skip_exists?: boolean
}
export interface DataFactoryBatchGenerateResult {
  success: number
  skipped: number
  failed: number
  items: Array<{ table_name: string; name: string; status: 'success' | 'failed' | 'skipped'; entity_id: number | null; field_count: number; message: string }>
}

export interface DataFactoryTemplateQuery extends AssetQuery {
  entity?: DataFactoryId
  entity__datasource_alias_id?: DataFactoryId
  usage_scope?: number
  usage_scope__in?: string
  config_status?: number
}
export interface DataFactoryTemplateItemInput {
  id?: DataFactoryId | null
  child_template: DataFactoryId | null
  name: string
  sort?: number
  field_overrides?: DataFactoryFieldOverrides
}
interface DataFactoryTemplateItemSaved extends AuditFields, Required<Omit<DataFactoryTemplateItemInput, 'id'>> {
  template: DataFactoryId
  update_user: number | null
}
export interface DataFactoryPostUpdate {
  target_node: string
  target_field: string
  source_node: string
  source_field: string
  sort: number
}
export interface DataFactoryTemplatePayload {
  name: string
  project_product: DataFactoryId | null
  module: DataFactoryId | null
  entity: DataFactoryId | null
  description?: string | null
  field_overrides?: DataFactoryAnyFieldOverrides
  output_config?: DataFactoryOutputConfig
  post_insert_updates?: DataFactoryPostUpdate[]
  cleanup_strategy?: number | null
  cleanup_resources?: unknown[]
  is_default?: boolean
  usage_scope?: number
  status?: number
  items?: DataFactoryTemplateItemInput[]
}
export type DataFactoryTemplateUpdate = Partial<DataFactoryTemplatePayload> & { id: DataFactoryId }
export interface DataFactoryTemplateSaved extends AuditFields, Omit<Required<DataFactoryTemplatePayload>, 'items' | 'module' | 'field_overrides' | 'cleanup_strategy'> {
  module: DataFactoryId | null
  update_user: number | null
  config_status: number
  cleanup_strategy: number
  field_overrides: DataFactoryFieldOverrides
  items: DataFactoryTemplateItemSaved[]
}
export interface DataFactoryTemplateRecord extends Omit<DataFactoryTemplateSaved, 'project_product' | 'module' | 'entity' | 'items' | 'update_user'> {
  project_product: ProductCatalogRecord
  module: ModuleListRecord | null
  entity: DataFactoryEntityRecord
  update_user: UserReference | null
  items: Array<Omit<DataFactoryTemplateItemSaved, 'update_user'> & {
    update_user: UserReference | null
    child_template_detail: (Pick<DataFactoryTemplateSaved, 'id' | 'name' | 'field_overrides' | 'output_config' | 'cleanup_strategy' | 'cleanup_resources' | 'post_insert_updates'> & {
      entity: { id: DataFactoryId; name: string | null; table_name: string | null }
    }) | null
  }>
}
export interface DataFactoryTemplateStatusPayload extends DataFactoryEntityStatusPayload { test_env?: DataFactoryId | null }
export interface DataFactoryTemplateSyncFieldsPayload { id: DataFactoryId; test_env?: DataFactoryId | null }
export interface DataFactoryTemplateCopyPayload extends DataFactoryTemplateSyncFieldsPayload { name?: string }
export interface DataFactoryTemplateDebugRunPayload {
  template_id: DataFactoryId
  overrides?: DataFactoryAnyFieldOverrides
  context?: DataFactoryObject
  test_object_id?: DataFactoryId
  test_env?: DataFactoryId | null
}
export interface DataFactoryTemplatePreviewPayload extends DataFactoryTemplateDebugRunPayload {
  preview_mode?: 'configuration'
  output_config?: DataFactoryOutputConfig
  post_insert_updates?: DataFactoryPostUpdate[]
  items?: DataFactoryTemplateItemInput[]
}
export interface DataFactoryTemplateDebugCleanupPayload { execution_id: DataFactoryId }
export interface DataFactoryPreviewTree {
  template_id: number | null
  entity_id: number | null
  alias: string
  action: string
  fields: DataFactoryPreviewField[]
  children: DataFactoryPreviewTree[]
}
export interface DataFactoryPreviewResult extends DataFactoryFieldPreviewResult {
  template: { id: DataFactoryId; name: string; alias: string }
  entity: { id: DataFactoryId; name: string; table_name: string | null; primary_key?: string; unique_key?: string | null }
  preview_mode?: 'configuration'
  output: DataFactoryObject
  resource_cleanup_preview: JsonValue[]
  missing_fields: DataFactoryPreviewField[]
  all_missing_fields?: unknown[]
  items?: DataFactoryPreviewResult[]
  dependencies: DataFactoryPreviewResult[]
  dependency_tree: DataFactoryPreviewTree
  can_debug_run: boolean
  configuration_valid?: boolean
  runtime_context_required?: boolean
  context?: DataFactoryObject
  database?: { id: DataFactoryId; name: string; db_type: number; host: string; port: number }
  post_insert_updates?: Array<{ valid?: boolean; message?: string; sql_template?: string }>
}

export interface DataFactoryCaseConfigQuery extends DataFactoryPageQuery {
  source_type: number
  source_id?: DataFactoryId
  case?: DataFactoryId
}
export interface DataFactoryCaseConfigPayload {
  expected_update_time?: string
  release_id?: number | null
  source_type: number
  case?: DataFactoryId
  source_id?: DataFactoryId
  template: DataFactoryId
  name?: string | null
  stage: number
  sort?: number
  field_overrides?: unknown
  cleanup_strategy?: number | null | ''
  status?: number
}
export type DataFactoryCaseConfigUpdate = Partial<DataFactoryCaseConfigPayload> & { id: DataFactoryId }
export interface DataFactoryCaseConfigSaved extends AuditFields, Required<Omit<DataFactoryCaseConfigPayload, 'case' | 'cleanup_strategy'>> {
  cleanup_strategy: number | null
  update_user: number | null
}
export interface DataFactoryCaseConfigRecord extends Omit<DataFactoryCaseConfigSaved, 'template' | 'update_user'> {
  case: DataFactoryId
  template: DataFactoryTemplateRecord
  update_user: UserReference | null
}
export interface DataFactoryCaseConfigSortPayload {
  expected_update_time?: string
  release_id?: number | null
  source_type: number
  case_sort_list: Array<{ id: DataFactoryId; sort: number }>
}
export interface DataFactoryCaseConfigPreviewPayload extends Omit<DataFactoryTemplateDebugRunPayload, 'overrides'> {
  preview_mode?: 'configuration'
  source_type?: number
  source_id?: DataFactoryId | null
  field_overrides?: DataFactoryObject
}

export interface DataFactoryExecutionQuery extends DataFactoryPageQuery {
  execution_no?: string
  source_type?: number
  source_type__in?: string
  stage__in?: string
  status__in?: string
  cleanup_status__in?: string
  project_product?: DataFactoryId
  module?: DataFactoryId
  module__in?: string
  template?: DataFactoryId
}
export interface DataFactoryExecutionItemQuery extends DataFactoryPageQuery { execution?: DataFactoryId }
export interface DataFactoryExecutionDetailQuery {
  execution_id: DataFactoryId
  history_page?: number
  history_page_size?: number
}
export interface DataFactoryExecutionRecord extends AuditFields {
  execution_no: string
  source_type: number
  source_id: DataFactoryId | null
  source_display: string
  source_info: DataFactoryObject
  template: DataFactoryTemplateRecord | null
  project_product: ProductCatalogRecord
  module: ModuleListRecord | null
  stage: number
  status: number
  cleanup_status: number
  cleanup_time: string | null
  context: DataFactoryObject
  error_message: string | null
}
export interface DataFactoryExecutionItemRecord extends AuditFields {
  execution: DataFactoryExecutionRecord
  template: DataFactoryTemplateRecord | null
  database: DataFactoryDataSourceRecord | null
  datasource_binding: DataFactoryId | null
  alias: string
  primary_value: string | null
  data: JsonObject
  insert_data: JsonObject
  insert_sql: string | null
  insert_sql_params: unknown[]
  post_update_records: DataFactoryObject[]
  cleanup_strategy: number
  cleanup_order: number
  cleanup_status: number
  cleanup_error: string | null
  cleanup_time: string | null
  cleanup_sql: string | null
  cleanup_sql_params: unknown[]
  cleanup_resources: DataFactoryResourceCleanup
  cleanup_diagnostics: DataFactoryObject
  storage_snapshot: DataFactoryStorageSnapshot
  sql_executions: DataFactorySqlExecution[]
}
export interface DataFactoryStorageSnapshot {
  database_id: number | null
  database_name: string | null
  table_name: string | null
  primary_key: string | null
  [key: string]: unknown
}
export interface DataFactoryResourceCleanup {
  sql_cleaned?: boolean
  snapshots?: Array<{
    rule: { datasource_alias_id: number; mode: string; document_id_field?: string | null; tenant_lineage?: JsonValue }
    index: string
    document_id: string
  }>
  results?: Array<{
    snapshot_index?: number | null
    index: string
    document_id: string
    success: boolean
    checked_at: string
    error?: string | null
  }>
  checkpoints?: JsonObject[]
  unknown_permits?: JsonObject[]
  uncertain_requests?: JsonObject[]
  compensations?: JsonObject[]
}
export interface DataFactorySqlExecution {
  id: DataFactoryId
  datasource_type: number | null
  source_stage: string
  status: string
  source_detail: JsonObject
  sql_text: string
  sql_parameters: JsonValue
  result_preview: string
  result_truncated: boolean
  is_slow: boolean
  duration_ms: number | null
  row_count: number
  affected_rows: number
  error_message: string | null
  create_time: string
}
export interface DataFactoryCleanupHistoryEntry {
  id: string
  create_time: string
  kind: string
  kind_label: string
  operator_id: number | null
  factory_item_id: number
  api_resource_id: null
  evidence: {
    message: string
    sql_verified: boolean | null
    es_verified: boolean | null
    snapshot_digest: string | null
    authorization_digest: string | null
    compensation: JsonObject | null
    api_recovery: JsonObject | null
    checkpoints: JsonObject[]
    results: JsonObject[]
  }
}
export interface DataFactoryExecutionDetail {
  execution: DataFactoryExecutionRecord
  items: DataFactoryExecutionItemRecord[]
  context: JsonObject
  cleanup_history: { items: DataFactoryCleanupHistoryEntry[]; page: number; page_size: number; count: number }
  sql_executions: DataFactorySqlExecution[]
}
export interface DataFactoryExecutionCleanupPayload {
  execution_id: DataFactoryId
  compensation?: { item_id: DataFactoryId; snapshot_index: number; reason: string; tenant_lineage: unknown }
  preview?: boolean
  preview_token?: string
  confirm_text?: string
}
export interface DataFactoryExecutionBatchCleanupPayload { execution_ids: DataFactoryId[] }
export interface DataFactoryCleanupResult {
  execution_id: DataFactoryId
  success: number
  fail: number
  skipped: number
  pending?: number
  errors: Array<{ error: string; item_id?: DataFactoryId }>
  cleanup_task_id?: DataFactoryId | null
  already_cleaned?: boolean
  force_cleanup?: boolean
  message?: string
}
export interface DataFactoryCompensationPreview {
  preview_token: string
  confirm_text: string
  index: string
  document_id: string
  original_mode: string
  effective_mode: string
  compensation: DataFactoryObject
  changes_original_snapshot: false
}
export interface DataFactoryBatchCleanupResult {
  total: number
  success: number
  fail: number
  skipped: number
  results: Array<{ execution_id: DataFactoryId; execution_no?: string; status: string; message: string; cleanup_result?: DataFactoryCleanupResult }>
}

export interface DataFactoryDebugResult {
  execution_id: number
  cleanup_status: number
  execution_no: string
  context: DataFactoryObject
  data: DataFactoryObject
  output: DataFactoryObject
  items: DataFactoryObject[]
  post_insert_updates: DataFactoryObject[]
  items_output: Record<string, DataFactoryObject>
}
