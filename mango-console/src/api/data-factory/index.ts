import { deleted, get, post, put, type Response } from '@/api/http'
import type {
  DataFactoryBatchCleanupResult,
  DataFactoryBatchGeneratePayload,
  DataFactoryBatchGenerateResult,
  DataFactoryCaseConfigSaved,
  DataFactoryCaseConfigUpdate,
  DataFactoryCleanupResult,
  DataFactoryCompensationPreview,
  DataFactoryDatasourceAliasSaved,
  DataFactoryDatasourceAliasUpdate,
  DataFactoryDatasourceBindingSaved,
  DataFactoryDatasourceBindingUpdate,
  DataFactoryDebugResult,
  DataFactoryEntitySaved,
  DataFactoryEntityStatusResult,
  DataFactoryEntityUpdate,
  DataFactoryFieldPreviewResult,
  DataFactoryFieldSaved,
  DataFactoryPreviewResult,
  DataFactoryTemplateCopyPayload,
  DataFactoryTemplateSaved,
  DataFactoryTemplateUpdate,
  DataFactoryCaseConfigPayload,
  DataFactoryCaseConfigPreviewPayload,
  DataFactoryCaseConfigQuery,
  DataFactoryCaseConfigRecord,
  DataFactoryCaseConfigSortPayload,
  DataFactoryDatasourceAliasPayload,
  DataFactoryDatasourceAliasQuery,
  DataFactoryDatasourceAliasRecord,
  DataFactoryDatasourceBindingPayload,
  DataFactoryDatasourceBindingQuery,
  DataFactoryDatasourceBindingRecord,
  DataFactoryDiscoverTableItem,
  DataFactoryDiscoverTablePayload,
  DataFactoryDiscoverTableSchema,
  DataFactoryDiscoverTablesPayload,
  DataFactoryEntityPayload,
  DataFactoryEntityQuery,
  DataFactoryEntityRecord,
  DataFactoryEntityStatusLogQuery,
  DataFactoryEntityStatusLogRecord,
  DataFactoryEntityStatusPayload,
  DataFactoryExecutionBatchCleanupPayload,
  DataFactoryExecutionCleanupPayload,
  DataFactoryExecutionDetail,
  DataFactoryExecutionDetailQuery,
  DataFactoryExecutionItemQuery,
  DataFactoryExecutionItemRecord,
  DataFactoryExecutionQuery,
  DataFactoryExecutionRecord,
  DataFactoryFieldBatchSavePayload,
  DataFactoryFieldPreviewPayload,
  DataFactoryFieldQuery,
  DataFactoryFieldRecord,
  DataFactoryTemplateDebugCleanupPayload,
  DataFactoryTemplateDebugRunPayload,
  DataFactoryTemplatePayload,
  DataFactoryTemplatePreviewPayload,
  DataFactoryTemplateQuery,
  DataFactoryTemplateRecord,
  DataFactoryTemplateStatusPayload,
  DataFactoryTemplateSyncFieldsPayload,
} from './types'

export function getDataFactoryDatasourceAlias(data: DataFactoryDatasourceAliasQuery) {
  return get<DataFactoryDatasourceAliasRecord[]>({ url: '/data-factory/datasource-alias', data: () => data })
}

export function postDataFactoryDatasourceAlias(data: DataFactoryDatasourceAliasPayload) {
  return post<DataFactoryDatasourceAliasSaved>({ url: '/data-factory/datasource-alias', data: () => data })
}

export function putDataFactoryDatasourceAlias(data: DataFactoryDatasourceAliasUpdate) {
  return put<DataFactoryDatasourceAliasSaved>({ url: '/data-factory/datasource-alias', data: () => data })
}

export function deleteDataFactoryDatasourceAlias(id: number | string[] | number[]) {
  return deleted<null>({ url: '/data-factory/datasource-alias', data: () => ({ id }) })
}

export function getDataFactoryDatasourceBinding(data: DataFactoryDatasourceBindingQuery) {
  return get<DataFactoryDatasourceBindingRecord[]>({ url: '/data-factory/datasource-binding', data: () => data })
}

export function postDataFactoryDatasourceBinding(data: DataFactoryDatasourceBindingPayload) {
  return post<DataFactoryDatasourceBindingSaved>({
    url: '/data-factory/datasource-binding',
    data: () => data,
  })
}

export function putDataFactoryDatasourceBinding(data: DataFactoryDatasourceBindingUpdate) {
  return put<DataFactoryDatasourceBindingSaved>({ url: '/data-factory/datasource-binding', data: () => data })
}

export function deleteDataFactoryDatasourceBinding(id: number | string[] | number[]) {
  return deleted<null>({ url: '/data-factory/datasource-binding', data: () => ({ id }) })
}

export function getDataFactoryEntity(data: DataFactoryEntityQuery) {
  return get<DataFactoryEntityRecord[]>({ url: '/data-factory/entity', data: () => data })
}

export function postDataFactoryEntity(data: DataFactoryEntityPayload) {
  return post<DataFactoryEntitySaved>({ url: '/data-factory/entity', data: () => data })
}

export function putDataFactoryEntity(data: DataFactoryEntityUpdate) {
  return put<DataFactoryEntitySaved>({ url: '/data-factory/entity', data: () => data })
}

export function deleteDataFactoryEntity(id: number | string[] | number[]) {
  return deleted<null>({ url: '/data-factory/entity', data: () => ({ id }) })
}

export function postDataFactoryEntityCopy(data: DataFactoryEntityPayload) {
  return post<never>({ url: '/data-factory/entity/copy', data: () => data })
}

export function postDataFactoryEntityBatchGenerate(data: DataFactoryBatchGeneratePayload) {
  return post<DataFactoryBatchGenerateResult>({ url: '/data-factory/entity/batch-generate', data: () => data })
}

export function putDataFactoryEntityStatus(data: DataFactoryEntityStatusPayload) {
  return put<DataFactoryEntityStatusResult>({ url: '/data-factory/entity/status', data: () => data })
}

export function getDataFactoryEntityStatusLog(data: DataFactoryEntityStatusLogQuery) {
  return get<DataFactoryEntityStatusLogRecord[]>({ url: '/data-factory/entity/status-log', data: () => data })
}

export function getDataFactoryField(data: DataFactoryFieldQuery) {
  return get<DataFactoryFieldRecord[]>({ url: '/data-factory/field', data: () => data })
}

export function postDataFactoryFieldBatchSave(data: DataFactoryFieldBatchSavePayload) {
  return post<DataFactoryFieldSaved[]>({ url: '/data-factory/field/batch-save', data: () => data })
}

export function postDataFactoryFieldPreviewValues(data: DataFactoryFieldPreviewPayload) {
  return post<DataFactoryFieldPreviewResult>({ url: '/data-factory/field/preview-values', data: () => data })
}

export function postDataFactoryDiscoverTables(data: DataFactoryDiscoverTablesPayload) {
  return post<DataFactoryDiscoverTableItem[]>({ url: '/data-factory/discover/tables', data: () => data })
}

export function postDataFactoryDiscoverTable(data: DataFactoryDiscoverTablePayload) {
  return post<DataFactoryDiscoverTableSchema>({ url: '/data-factory/discover/table', data: () => data })
}

export function getDataFactoryTemplate(data: DataFactoryTemplateQuery, timeout?: number) {
  return get<DataFactoryTemplateRecord[]>({ url: '/data-factory/template', data: () => data, timeout })
}

export function postDataFactoryTemplate(data: DataFactoryTemplatePayload) {
  return post<DataFactoryTemplateSaved>({ url: '/data-factory/template', data: () => data })
}

export function putDataFactoryTemplate(data: DataFactoryTemplateUpdate) {
  return put<DataFactoryTemplateSaved>({ url: '/data-factory/template', data: () => data })
}

export function deleteDataFactoryTemplate(id: number | string[] | number[]) {
  return deleted<null>({ url: '/data-factory/template', data: () => ({ id }) })
}

export function postDataFactoryTemplateCopy(data: DataFactoryTemplateCopyPayload) {
  return post<DataFactoryTemplateSaved>({ url: '/data-factory/template/copy', data: () => data })
}

export function putDataFactoryTemplateStatus(data: DataFactoryTemplateStatusPayload) {
  return put<DataFactoryTemplateSaved>({ url: '/data-factory/template/status', data: () => data })
}

export function postDataFactoryTemplateSyncFields(data: DataFactoryTemplateSyncFieldsPayload) {
  return post<DataFactoryTemplateSaved>({ url: '/data-factory/template/sync-fields', data: () => data })
}

export function postDataFactoryTemplateDebugRun(data: DataFactoryTemplateDebugRunPayload) {
  return post<DataFactoryDebugResult>({ url: '/data-factory/template/debug-run', data: () => data })
}

export function postDataFactoryTemplatePreview(data: DataFactoryTemplatePreviewPayload) {
  return post<DataFactoryPreviewResult>({ url: '/data-factory/template/preview', data: () => data })
}

export function postDataFactoryTemplateDebugCleanup(data: DataFactoryTemplateDebugCleanupPayload) {
  return post<DataFactoryCleanupResult>({ url: '/data-factory/template/debug-cleanup', data: () => data })
}

export function getDataFactoryCaseConfig(data: DataFactoryCaseConfigQuery) {
  return get<DataFactoryCaseConfigRecord[]>({ url: '/data-factory/case-config', data: () => data })
}

export function postDataFactoryCaseConfig(data: DataFactoryCaseConfigPayload) {
  return post<DataFactoryCaseConfigSaved>({ url: '/data-factory/case-config', data: () => data })
}

export function putDataFactoryCaseConfig(data: DataFactoryCaseConfigUpdate) {
  return put<DataFactoryCaseConfigSaved>({ url: '/data-factory/case-config', data: () => data })
}

export function putDataFactoryCaseConfigSort(data: DataFactoryCaseConfigSortPayload) {
  return put<{ expected_update_time: string } | null>({ url: '/data-factory/case-config/sort', data: () => data })
}

export function deleteDataFactoryCaseConfig(id: number | string | string[] | number[],
                                           draft?: { expected_update_time: string; release_id?: number | null }) {
  return deleted<{ expected_update_time: string } | null>({
    url: '/data-factory/case-config', data: () => ({ id, ...draft }),
  })
}

export function postDataFactoryCaseConfigPreview(data: DataFactoryCaseConfigPreviewPayload) {
  return post<DataFactoryPreviewResult>({ url: '/data-factory/case-config/preview', data: () => data })
}

export function getDataFactoryExecution(data: DataFactoryExecutionQuery) {
  return get<DataFactoryExecutionRecord[]>({ url: '/data-factory/execution', data: () => data })
}

export function getDataFactoryExecutionItem(data: DataFactoryExecutionItemQuery) {
  return get<DataFactoryExecutionItemRecord[]>({ url: '/data-factory/execution/item', data: () => data })
}

export function getDataFactoryExecutionDetail(data: DataFactoryExecutionDetailQuery) {
  return get<DataFactoryExecutionDetail>({ url: '/data-factory/execution/detail', data: () => data })
}

export function postDataFactoryExecutionCleanup(data: DataFactoryExecutionCleanupPayload & { compensation?: never }): Promise<Response<DataFactoryCleanupResult>>
export function postDataFactoryExecutionCleanup(data: DataFactoryExecutionCleanupPayload): Promise<Response<DataFactoryCleanupResult | DataFactoryCompensationPreview>>
export function postDataFactoryExecutionCleanup(data: DataFactoryExecutionCleanupPayload) {
  return post<DataFactoryCleanupResult | DataFactoryCompensationPreview>({ url: '/data-factory/execution/cleanup', data: () => data })
}

export function postDataFactoryExecutionBatchCleanup(data: DataFactoryExecutionBatchCleanupPayload) {
  return post<DataFactoryBatchCleanupResult>({ url: '/data-factory/execution/batch-cleanup', data: () => data })
}
