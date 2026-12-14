import type { JsonObject } from '@/types/apitest/case'
import type { UserReference } from '@/api/user/profile-types'

export interface HomePageQuery { page?: number; pageSize?: number }

export interface ProjectQualityItem {
  project_id: number | null
  project_name: string | null
  report_count: number
  success_count: number
  fail_count: number
  warning_count: number
  other_count: number
  pass_rate: number | null
}

export interface HomeReportCounts {
  success: number
  fail: number
  warning: number
  proceed: number
  stay_begin: number
  stopped: number
}

export interface HomeDateRange { start_date: string; end_date: string }

export interface HomeReportTotals extends HomeDateRange {
  status_counts: HomeReportCounts & { blocked: number }
  final_pass_rate: number | null
  total: number
}

export interface HomeCaseCount {
  name: string
  value: number
}

export interface HomeExecutionTrend {
  api_label: string
  labels: string[]
  api_count: number[]
  ui_count: number[]
  pytest_count: number[]
  pass_rate: Array<number | null>
}

export type HomeTrendWeeks = 4 | 12

export interface HomeWeeklyTotals extends HomeExecutionTrend { periods: HomeDateRange[] }

export interface HomeActivityDay { date: string; active_users: number }

export interface HomeActivity extends HomeDateRange {
  user_ids: number[]
  name: string[]
  total_logins: number[]
  active_users: number
  total_users: number
  activity_rate: number
  visit_count: number
  daily_activity: HomeActivityDay[]
  rank_total: number
  page: number
  page_size: number
}

export interface HomeStatistics {
  uiStats: {
    elementCount: number
    pageCount: number
    stepCount: number
    caseCount: number
    publicCount: number
    authConfigCount: number
  }
  apiStats: {
    interfaceCount: number
    caseCount: number
    publicCount: number
    headerCount: number
    authConfigCount: number
  }
  pytestStats: {
    projectCount: number
    caseCount: number
    fileCount: number
    boundProjectCount: number
    boundProductCount: number
  }
  dataFactoryStats: {
    datasourceCount: number
    datasourceBindingCount: number
    entityCount: number
    fieldCount: number
    templateCount: number
    caseConfigCount: number
  }
  testConfigStats: {
    projectCount: number
    projectProductCount: number
    databaseCount: number
    testObjectCount: number
    testFileCount: number
  }
  scheduledTaskStats: {
    taskCount: number
    strategyCount: number
    fireRecordCount: number
    systemJobCount: number
  }
}

export interface WorkbenchTodoQuery extends HomePageQuery {
  status?: 'pending' | 'handled'
  source_type?: number
  event_type?: number
}

export interface WorkbenchTodoRecord {
  id: number
  source_type: number
  source_type_name: string
  source_id: number
  event_type: number
  event_type_name: string
  severity: number
  severity_name: string
  status: number
  status_name: string
  title: string
  summary: string
  due_at: string | null
  occurred_at: string
  project_product: { id: number; name: string; project: { id: number; name: string } }
  module: { id: number; name: string } | null
  details: JsonObject
  owners: UserReference[]
  handled_by: { id: number; name: string } | null
  handled_at: string | null
  handle_note: string | null
  can_mark_handled: boolean
}

export interface WorkbenchTodoPage {
  items: WorkbenchTodoRecord[]
  count: number
  page: number
  page_size: number
  summary: {
    pending: number
    expiring: number
    expired: number
    refresh_failed: number
    schema_invalid: number
    schema_review: number
    cleanup_failed: number
    cleanup_required: number
    api_case_prepublication_review: number
  }
}
