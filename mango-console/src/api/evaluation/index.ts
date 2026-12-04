import { deleted, get, post, put } from '@/api/http'
import type { EvaluationJsonObject } from './shared-types'
import type {
  EvaluationAiProfile, EvaluationCase, EvaluationCaseCreate, EvaluationCaseQuery, EvaluationCaseRow,
  EvaluationCaseStatusAck, EvaluationCaseUpdate, EvaluationGradingPreview, EvaluationInterfaceChoice,
  EvaluationInterfaceQuery,
} from './case-types'
import type {
  EvaluationApiCaseAudit, EvaluationApiCaseImport, EvaluationDataset, EvaluationDatasetCreate,
  EvaluationDatasetInputPreview, EvaluationDatasetItem, EvaluationDatasetItemCreate,
  EvaluationDatasetItemsQuery, EvaluationDatasetItemUpdate, EvaluationDatasetQuality,
  EvaluationDatasetQuery, EvaluationDatasetRow, EvaluationDatasetUpdate, EvaluationDatasetVersion,
  EvaluationDatasetVersionCreate, EvaluationDatasetVersionUpdate, EvaluationWorkflowResource,
  EvaluationWorkflowResourceQuery,
} from './dataset-types'
import type {
  EvaluationCaseExecution, EvaluationExecutionAck, EvaluationExecutionCreate, EvaluationExecutionQuery,
  EvaluationExecutionRow, EvaluationItemResult, EvaluationItemResultRow, EvaluationItemResultsQuery,
} from './execution-types'
import type {
  EvaluationCollection, EvaluationGraderCatalogEntry, EvaluationGraderQuery, EvaluationPage,
  EvaluationPageQuery,
} from './shared-types'

const base = '/evaluation'

export const getEvaluationAiProfiles = (id: number) => get<EvaluationAiProfile[]>({ url: `${base}/case/${id}/ai-profiles` })
export const getEvaluationDatasets = (data: EvaluationDatasetQuery) => get<EvaluationDatasetRow[]>({ url: `${base}/dataset`, data: () => data })
export const createEvaluationDataset = (data: EvaluationDatasetCreate) => post<EvaluationDataset>({ url: `${base}/dataset`, data: () => data })
export const updateEvaluationDataset = (data: EvaluationDatasetUpdate) => put<EvaluationDataset>({ url: `${base}/dataset`, data: () => data })
export const deleteEvaluationDataset = (id: number) => deleted<null>({ url: `${base}/dataset`, data: () => ({ id }) })
export const getDatasetVersions = (id: number, data: EvaluationPageQuery = {}) => get<EvaluationPage<EvaluationDatasetVersion>>({ url: `${base}/dataset/${id}/versions`, data: () => data })
export const createDatasetVersion = (id: number, data: EvaluationDatasetVersionCreate) => post<EvaluationDatasetVersion>({ url: `${base}/dataset/${id}/versions`, data: () => data })
export const updateDatasetVersion = (id: number, data: EvaluationDatasetVersionUpdate) => put<EvaluationDatasetVersion>({ url: `${base}/dataset/version/${id}`, data: () => data })
export const deleteDatasetVersion = (id: number) => deleted<null>({ url: `${base}/dataset/version/${id}` })
export const getDatasetWorkflowResources = (id: number, data: EvaluationWorkflowResourceQuery) => get<EvaluationCollection<EvaluationWorkflowResource>>({ url: `${base}/dataset/version/${id}/workflow-resources`, data: () => data })
export const previewDatasetInputs = (id: number, data: EvaluationDatasetInputPreview) => post<EvaluationJsonObject>({ url: `${base}/dataset/version/${id}/input-preview`, data: () => data })
export const publishDatasetVersion = (id: number) => post<EvaluationDatasetVersion>({ url: `${base}/dataset/version/${id}/publish`, data: () => ({}) })
export const getDatasetQuality = (id: number) => get<EvaluationDatasetQuality>({ url: `${base}/dataset/version/${id}/quality` })
export const acknowledgeDatasetQuality = (id: number) => post<EvaluationDatasetQuality>({ url: `${base}/dataset/version/${id}/quality/acknowledge`, data: () => ({}) })
export const auditDatasetApiCases = (id: number, ids: number[]) => post<EvaluationApiCaseAudit>({ url: `${base}/dataset/version/${id}/api-cases/audit`, data: () => ({ case_ids: ids }) })
export const importDatasetApiCases = (id: number, ids: number[], allowMissingExpected = false) => post<EvaluationApiCaseImport>({ url: `${base}/dataset/version/${id}/api-cases/import`, data: () => ({ case_ids: ids, allow_missing_expected: allowMissingExpected }) })
export const getEvaluationDatasetItems = (id: number, data: EvaluationDatasetItemsQuery) => get<EvaluationPage<EvaluationDatasetItem>>({ url: `${base}/dataset/version/${id}/items`, data: () => data })
export const createEvaluationDatasetItem = (id: number, data: EvaluationDatasetItemCreate) => post<EvaluationDatasetItem>({ url: `${base}/dataset/version/${id}/items`, data: () => data })
export const updateEvaluationDatasetItem = (data: EvaluationDatasetItemUpdate) => put<EvaluationDatasetItem>({ url: `${base}/dataset/item/${data.id}`, data: () => data })
export const deleteEvaluationDatasetItem = (id: number) => deleted<null>({ url: `${base}/dataset/item/${id}`, data: () => ({}) })
export const getDatasetGraderCatalog = () => get<EvaluationGraderCatalogEntry[]>({ url: `${base}/dataset/graders` })

export const getEvaluationCases = (data: EvaluationCaseQuery) => get<EvaluationPage<EvaluationCaseRow>>({ url: `${base}/case`, data: () => data })
export const getEvaluationCase = (id: number) => get<EvaluationCase>({ url: `${base}/case/${id}` })
export const getEvaluationInterfaces = (id: number, data: EvaluationInterfaceQuery) => get<EvaluationCollection<EvaluationInterfaceChoice>>({ url: `${base}/case/${id}/interfaces`, data: () => data })
export const createEvaluationCase = (data: EvaluationCaseCreate) => post<EvaluationCase>({ url: `${base}/case`, data: () => data })
export const updateEvaluationCase = (data: EvaluationCaseUpdate) => put<EvaluationCaseStatusAck>({ url: `${base}/case`, data: () => data })
export const deleteEvaluationCase = (id: number) => deleted<null>({ url: `${base}/case`, data: () => ({ id }) })
export const copyEvaluationCase = (id: number) => post<EvaluationCase>({ url: `${base}/case/${id}/copy`, data: () => ({}) })
export const getCaseGradingPreview = (id: number) => get<EvaluationGradingPreview>({ url: `${base}/case/${id}/grading-preview` })
export const getCaseGraderCatalog = () => get<EvaluationGraderCatalogEntry[]>({ url: `${base}/case/graders` })
export const getGraderCatalog = (data: EvaluationGraderQuery = {}) => get<EvaluationCollection<EvaluationGraderCatalogEntry>>({ url: `${base}/graders`, data: () => data })
export const getGrader = (key: string, version: number) => get<EvaluationGraderCatalogEntry>({ url: `${base}/graders/${encodeURIComponent(key)}/versions/${version}` })

const executionBase = (id: number) => `${base}/case/${id}/executions`
export const executeEvaluationCase = (id: number, data: EvaluationExecutionCreate, key: string) => post<EvaluationExecutionAck>({ url: `${base}/case/${id}/execute`, data: () => data, headers: { 'Idempotency-Key': key } })
export const getCaseExecutions = (id: number, data: EvaluationExecutionQuery) => get<EvaluationPage<EvaluationExecutionRow>>({ url: executionBase(id), data: () => data })
export const getLatestCaseExecution = (id: number, environment?: number) => get<EvaluationCaseExecution | null>({ url: `${executionBase(id)}/latest`, data: () => ({ test_env: environment }) })
export const getCaseExecution = (id: number, execution: number) => get<EvaluationCaseExecution>({ url: `${executionBase(id)}/${execution}` })
export const getCaseExecutionItems = (id: number, execution: number, data: EvaluationItemResultsQuery) => get<EvaluationPage<EvaluationItemResultRow>>({ url: `${executionBase(id)}/${execution}/items`, data: () => data })
export const getCaseExecutionItem = (id: number, execution: number, item: number) => get<EvaluationItemResult>({ url: `${executionBase(id)}/${execution}/items/${item}` })
export const stopCaseExecution = (id: number, execution: number) => post<null>({ url: `${executionBase(id)}/${execution}/stop`, data: () => ({}) })
export const retryCaseExecution = (id: number, execution: number, key: string) => post<EvaluationExecutionAck>({ url: `${executionBase(id)}/${execution}/retry`, data: () => ({}), headers: { 'Idempotency-Key': key } })
