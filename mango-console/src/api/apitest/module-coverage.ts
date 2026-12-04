import { get, post, put } from '@/api/http'
import type {
  CoverageCaseFlow, CoverageCaseRecord, CoverageCaseSnapshot, CoverageInterfaceDetail,
  CoverageInterfaceRecord, CoverageInterfaceSnapshot, CoverageMetrics, CoverageQuery, CoverageScanRecord,
  CoverageScanUploadStatus, CoverageScanValidation, CoverageSnapshotDiff,
} from './module-coverage-types'

export interface PageResult<T> {
  items: T[]
  count: number
  page: number
  page_size: number
}

const base = '/api/module-coverage'

export interface CoverageOverviewCounts {
  analyzed_interface_count: number
  pending_analysis_count: number
  analysis_gap_count: number
  analysis_review_count?: number
  deferred_analysis_count: number
  analysis_rate: number | null
  excluded_interface_count?: number
  interface_count: number
  bound_count: number
  target_count: number
  completed_count: number
  deferred_count: number
  incomplete_interface_count: number
  covered_interface_count: number
  partial_interface_count: number
  uncovered_interface_count: number
  deferred_interface_count: number
  interface_coverage_rate: number | null
  binding_rate: number | null
  automation_rate: number | null
}

export interface CoverageModuleOverview extends CoverageOverviewCounts {
  id: number
  parent_id: number | null
  project_product_id: number
  project_name: string
  product_name: string
  name: string
  full_path: string
  is_leaf: boolean
  scan_completed: boolean
  inventory_completed: boolean
  inventory_status: 'completed' | 'review' | 'pending'
  inventory_reason: string
  inventory_scan_ids: number[]
  latest_scan_id: number | null
  applied_scan_id: number | null
  latest_scan_status: string | null
}

export interface CoverageOverview {
  project_inventory_summary: { leaf_count: number; inventoried_count: number; uninventoried_count: number; inventory_review_count?: number; inventory_rate: number | null }
  project_scan_summary?: { leaf_count: number; scanned_count: number; unscanned_count: number }
  summary: CoverageOverviewCounts & {
    module_count: number
    leaf_count: number
    scanned_count: number
    unscanned_count: number
  }
  modules: CoverageModuleOverview[]
  interface_gaps: Array<{
    id: number
    module_id: number
    project_product_id: number
    module_path: string
    name: string
    method: string
    url: string
    bound: boolean
    incomplete: boolean
    target_count: number
    completed_count: number
    deferred_count: number
  }>
  interface_gap_count: number
}

export type CoverageOverviewStatistics = Pick<CoverageOverview, 'summary' | 'interface_gaps' | 'interface_gap_count'>

export function getCoverageOverview(data: CoverageQuery) {
  return get<CoverageOverviewStatistics>({ url: `${base}/overview`, data: () => ({ ...data, section: 'summary' }) })
}

export function getCoverageInventory(data: CoverageQuery) {
  return get<Pick<CoverageOverview, 'project_inventory_summary'>>({
    url: `${base}/overview`, data: () => ({ ...data, section: 'inventory' }),
  })
}

export function getCoverageModuleProgress(data: CoverageQuery) {
  return get<PageResult<CoverageModuleOverview>>({
    url: `${base}/overview`, data: () => ({ ...data, section: 'modules' }),
  })
}

export function getCoverageMetrics(data: {
  project_product?: number
  module?: number
  module__in?: string
  repository_key?: string
  branch?: string
}) {
  return get<CoverageMetrics>({ url: `${base}/metrics`, data: () => data })
}

export function getCoverageCases(data: CoverageQuery) {
  return get<PageResult<CoverageCaseRecord>>({ url: `${base}/cases`, data: () => data })
}

export function getCoverageInterfaces(data: CoverageQuery) {
  return get<PageResult<CoverageInterfaceRecord>>({ url: `${base}/interfaces`, data: () => data })
}

export function updateCoverageInterfacePolicy(interfaceIds: number[], policy: string, reason = '') {
  return post<{ updated: number; interface_ids: number[]; coverage_policy: string; coverage_reason: string }>({ url: `${base}/interfaces/policy`, data: () => ({ interface_ids: interfaceIds, policy, reason }) })
}

export function getCoverageInterfaceDetail(data: { id: number; case_page?: number; case_page_size?: number }) {
  return get<CoverageInterfaceDetail>({ url: `${base}/interfaces/detail`, data: () => data })
}

export function getCoverageInterfaceSnapshots(id: number, page = 1, pageSize = 10) {
  return get<PageResult<CoverageInterfaceSnapshot>>({
    url: `${base}/interfaces/snapshots`,
    data: () => ({ id, page, pageSize }),
  })
}

export function getCoverageInterfaceDiff(
  id: number,
  currentSnapshotId?: number,
  previousSnapshotId?: number
) {
  return get<CoverageSnapshotDiff<CoverageInterfaceSnapshot>>({
    url: `${base}/interfaces/diff`,
    data: () => ({
      id,
      current_snapshot_id: currentSnapshotId,
      previous_snapshot_id: previousSnapshotId,
    }),
  })
}

export function getCoverageCaseDetail(id: number) {
  return get<CoverageCaseRecord & { current_snapshot_detail: CoverageCaseSnapshot }>({ url: `${base}/cases/detail`, data: () => ({ id }) })
}

export function getCoverageCaseFlow(id: number) {
  return get<CoverageCaseFlow>({ url: `${base}/cases/flow`, data: () => ({ id }) })
}

export function getCoverageCaseDiff(id: number) {
  return get<CoverageSnapshotDiff<CoverageCaseSnapshot>>({ url: `${base}/cases/diff`, data: () => ({ id }) })
}

export function getCoverageCaseSnapshots(id: number, page = 1, pageSize = 10) {
  return get<PageResult<CoverageCaseSnapshot>>({
    url: `${base}/cases/snapshots`,
    data: () => ({ id, page, pageSize }),
  })
}

export function bindCoverageApiCase(id: number, apiCaseId: number) {
  return put<CoverageCaseRecord>({ url: `${base}/cases/binding`, data: () => ({ id, api_case_id: apiCaseId }) })
}

export function archiveCoverageCases(ids: number[]) {
  return post<{ archived: number }>({ url: `${base}/cases/archive/batch`, data: () => ({ ids }) })
}

export function getCoverageScans(data: CoverageQuery) {
  return get<PageResult<CoverageScanRecord>>({ url: `${base}/scans`, data: () => data })
}

export function getCoverageScanDetail(id: number) {
  return get<CoverageScanRecord & { upload_status: CoverageScanUploadStatus }>({ url: `${base}/scans/detail`, data: () => ({ id }) })
}

export function getCoverageScanValidation(id: number) {
  return get<CoverageScanValidation>({ url: `${base}/scans/validation`, data: () => ({ id }) })
}

export function getCoverageScanUploadStatus(id: number, page = 1, pageSize = 100) {
  return get<CoverageScanUploadStatus>({ url: `${base}/scans/upload-status`, data: () => ({ id, page, pageSize }) })
}
