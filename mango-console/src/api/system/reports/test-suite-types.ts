import type { ProductCatalogRecord } from '../projects/catalog-types'
import type { ModuleSavedRecord } from '../projects/module-types'
import type { UserSavedRecord } from '@/api/user/profile-types'

export type ReportIdentifier = number | string

export interface TestSuiteFilters {
  id?: ReportIdentifier
  id__in?: string
  project_product?: ReportIdentifier
  module?: ReportIdentifier
  module__in?: string
  tasks_id?: ReportIdentifier
  tasks__task_group_id__in?: string
  tasks__isnull?: boolean
  status?: ReportIdentifier
  status__in?: string
  test_env?: ReportIdentifier
  test_env__in?: string
  execution_scene?: string
  execution_scene__in?: string
  execution_scope?: string
  execution_scope__in?: string
  case_type__in?: string
  user?: ReportIdentifier
  user__in?: string
  create_time__gte?: string
  create_time__lte?: string
  group_execution_id?: ReportIdentifier
}

export interface TestSuiteQuery extends TestSuiteFilters {
  page?: number
  pageSize?: number
}

export interface TestSuiteExecutionCounts {
  success: number
  fail: number
  warning: number
  proceed: number
  stay_begin: number
  stopped: number
  blocked: number
  total: number
  excluded_count: number
  excluded_items: number
  raw_total: number
  not_executed?: number
  execution_failures?: number
  execution_warnings?: number
  execution_active?: number
}

export interface TestSuiteSavedRecord {
  id: ReportIdentifier
  project_product: number
  module: number | null
  user: number
  tasks: number | null
  create_time: string
  update_time: string
  test_env: number
  execution_name: string | null
  execution_scenes: string[]
  execution_scope: string
  api_concurrency_limit: number | null
  api_count_by_scenario: boolean
  status: number
  is_notice: number
  diagnostic_file_path: string | null
  report_retained: boolean
  report_retention_policy: string
  retained_summary: {
    version: number
    counter_data: Record<string, number | string>
    execution_summary: TestSuiteExecutionCounts
  } | null
}

interface TestSuiteScheduledTask {
  id: ReportIdentifier
  name: string
  project_product: number
  module: number | null
  task_group: ReportIdentifier | null
  task_group_revision: number | null
  update_user: number | null
  case_people: number
  notice_group: number | null
  is_notice: number
  fail_notice: number
  status: number
  test_envs: number[]
  case_types: number[]
  execution_scenes: string[]
  execution_scope: string
  timing_strategies: number[]
  api_concurrency_limit: number | null
  diagnostic_file_path: string | null
  report_retention_policy: string
  create_time: string
  update_time: string
}

export interface TestSuiteRecord extends Omit<TestSuiteSavedRecord, 'project_product' | 'module' | 'user' | 'tasks'> {
  project_product: ProductCatalogRecord
  module: ModuleSavedRecord | null
  user: UserSavedRecord
  tasks: TestSuiteScheduledTask | null
  execution_summary: TestSuiteExecutionCounts
  report_conclusion: number
  automation_types: number[]
}

export interface TestSuiteOverview {
  total: number
  status_distribution: Array<{ status: number; name: string; value: number }>
  source_distribution: { batch: number; scheduled: number }
  trend: Array<{
    start_date: string
    end_date: string
    label: string
    total: number
    batch_count: number
    scheduled_count: number
    success_count: number
    fail_count: number
    warning_count: number
    pass_rate: number | null
  }>
  successSun: number
  failSun: number
  success: number[]
  fail: number[]
}

export interface TestSuiteNoticeRequest {
  id: ReportIdentifier
  notice_group?: ReportIdentifier
}

export interface TestSuiteStopResult {
  test_suite_id: ReportIdentifier
  stopped_details: number
  notified_actuators: number
  status: number
}
