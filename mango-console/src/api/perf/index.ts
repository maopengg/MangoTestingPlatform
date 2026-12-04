import { deleted, get, http, post, put } from '@/api/http'
import request from '@/api/axios.config'

import type {
  PerfExecutorPreflight, PerfExecutorPreflightQuery, PerfScenarioConfiguration, PerfScenarioCreate,
  PerfScenarioDetail, PerfScenarioExecution, PerfScenarioExecutor, PerfScenarioQuery, PerfScenarioRecord,
  PerfScenarioSaved, PerfScenarioUpdate, PerfScriptPreview, PerfSourceCaseRelease,
} from './scenario-types'

import type {
  PerfMetricPage, PerfMetricQuery, PerfRequestSummary, PerfRunComparison, PerfRunDetail,
  PerfRunDispatch, PerfRunError, PerfRunNode, PerfRunOverview, PerfRunQuery, PerfRunRow,
  PerfRunStage, PerfRunStatusAck, PerfThreshold, PerfValidityResult,
} from './run-types'

export const getPerfScenarios = (data: PerfScenarioQuery) =>
  get<PerfScenarioRecord[]>({ url: '/perf/scenario', data: () => data })
export const createPerfScenario = (data: PerfScenarioCreate) =>
  post<PerfScenarioSaved>({ url: '/perf/scenario', data: () => data })
export const updatePerfScenario = (data: PerfScenarioUpdate) =>
  put<PerfScenarioSaved>({ url: '/perf/scenario', data: () => data })
export const deletePerfScenario = (id: number) =>
  deleted<null>({ url: '/perf/scenario', data: () => ({ id }) })
export const getPerfScenario = (id: number | string) =>
  get<PerfScenarioDetail>({ url: `/perf/scenario/${id}`, data: () => ({}) })
export const getPerfExecutors = () => get<PerfScenarioExecutor[]>({ url: '/perf/scenario/executors', data: () => ({}) })
export const getPerfScenarioSourceCases = (id: number | string) =>
  get<PerfSourceCaseRelease[]>({ url: `/perf/scenario/${id}/source-api-cases`, data: () => ({}) })
export const savePerfScenarioConfiguration = (id: number | string, data: PerfScenarioConfiguration) =>
  put<{ id: number; version: number }>({ url: `/perf/scenario/${id}/configuration`, data: () => data })
export const validatePerfScenario = (id: number | string) =>
  post<{ valid: true; snapshot_hash: string; step_count: number; duration_seconds: number }>({ url: `/perf/scenario/${id}/validate`, data: () => ({}) })
export const getPerfScenarioScriptPreview = (id: number | string) =>
  get<PerfScriptPreview>({ url: `/perf/scenario/${id}/script-preview`, data: () => ({}) })
export const executePerfScenario = (id: number | string, data: PerfScenarioExecution) =>
  post<PerfRunDispatch>({ url: `/perf/scenario/${id}/execute`, data: () => data })
export const preflightPerfScenario = (id: number | string, data: PerfExecutorPreflightQuery) =>
  post<PerfExecutorPreflight>({ url: `/perf/scenario/${id}/preflight`, data: () => data })

export const getPerfRuns = (data: PerfRunQuery) =>
  get<PerfRunRow[]>({ url: '/perf/run', data: () => data })
export const getPerfRun = (id: number | string) => get<PerfRunDetail>({ url: `/perf/run/${id}`, data: () => ({}) })
export const getPerfRunOverview = (id: number | string) =>
  get<PerfRunOverview>({ url: `/perf/run/${id}/overview`, data: () => ({}) })
export const getPerfRunMetrics = (id: number | string, data: PerfMetricQuery) =>
  get<PerfMetricPage>({ url: `/perf/run/${id}/metrics`, data: () => data })
export const getPerfRunRequests = (id: number | string) =>
  get<PerfRequestSummary[]>({ url: `/perf/run/${id}/requests`, data: () => ({}) })
export const getPerfRunStages = (id: number | string) =>
  get<PerfRunStage[]>({ url: `/perf/run/${id}/stages`, data: () => ({}) })
export const getPerfRunNodes = (id: number | string) =>
  get<PerfRunNode[]>({ url: `/perf/run/${id}/nodes`, data: () => ({}) })
export const getPerfRunCaptureDownload = (id: number | string, nodeId: number) =>
  get<{ url: string; name: string }>({ url: `/perf/run/${id}/nodes/${nodeId}/capture/download`, data: () => ({}) })
export const getPerfRunThresholds = (id: number | string) =>
  get<PerfThreshold[]>({ url: `/perf/run/${id}/thresholds`, data: () => ({}) })
export const getPerfRunValidity = (id: number | string) =>
  get<PerfValidityResult[]>({ url: `/perf/run/${id}/validity`, data: () => ({}) })
export const getPerfRunErrors = (id: number | string) =>
  get<PerfRunError[]>({ url: `/perf/run/${id}/errors`, data: () => ({}) })
export const stopPerfRun = (id: number | string) =>
  post<PerfRunStatusAck>({ url: `/perf/run/${id}/stop`, data: () => ({}) })
export const cancelPerfRun = (id: number | string) =>
  post<PerfRunStatusAck>({ url: `/perf/run/${id}/cancel`, data: () => ({}) })
export const setPerfRunBaseline = (id: number | string, name: string) =>
  post<{ id: number }>({ url: `/perf/run/${id}/set-baseline`, data: () => ({ name }) })
export const getPerfRunComparison = (id: number | string) =>
  get<PerfRunComparison>({ url: `/perf/run/${id}/comparison`, data: () => ({}) })
export const exportPerfRun = (id: number | string) =>
  request.get<Blob>(`/perf/run/${id}/export`, { responseType: 'blob' })
export const rerunPerfRun = (id: number | string, productionLoadConfirmed = false) =>
  post<PerfRunDispatch>({
    url: `/perf/run/${id}/rerun`,
    data: () => ({ production_load_confirmed: productionLoadConfirmed }),
  })
export const subscribePerfRun = (id: number | string, authorization?: string) =>
  post<{ ttl_seconds: number }>({ url: `/perf/run/${id}/realtime-subscription`, data: () => ({}), headers: authorization ? { Authorization: authorization } : undefined })
export const unsubscribePerfRun = (id: number | string, authorization?: string) =>
  http<{ ttl_seconds: number }>({ method: 'DELETE', url: `/perf/run/${id}/realtime-subscription`, data: () => ({}), headers: authorization ? { Authorization: authorization } : undefined })
