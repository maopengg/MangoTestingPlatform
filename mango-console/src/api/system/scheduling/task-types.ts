import type { JsonObject } from '@/types/apitest/case'
import type { ProductCatalogRecord } from '../projects/catalog-types'
import type { ModuleSavedRecord } from '../projects/module-types'
import type { TestSuiteSavedRecord } from '../reports/test-suite-types'
import type { NoticeGroupRecord } from '../resources/notice-group'
import type { SystemTimeSaved } from '../operations/time'
import type { UserReference, UserSavedRecord } from '@/api/user/profile-types'

export type ScheduleId = number | string
export interface SchedulePageQuery { page?: number; pageSize?: number }

export interface ScheduledTaskQuery extends SchedulePageQuery {
  id?: ScheduleId
  id__in?: string
  name?: string
  project_product?: ScheduleId
  module?: ScheduleId
  module__in?: string
  status?: number
  status__in?: string
  is_notice?: number
  is_notice__in?: string
  test_env?: number
  test_envs?: Array<number | string> | string
  case_type?: number
  case_types?: Array<number | string> | string
  timing_strategies?: ScheduleId
  timing_strategies__in?: string
  execution_scenes?: string | string[]
  execution_scope?: string
  execution_scope__in?: string
  case_people?: ScheduleId
  case_people__in?: string
  update_user__in?: string
  task_group?: ScheduleId
  task_group__isnull?: boolean
}
export interface ScheduledTaskCreate {
  name: string
  project_product: ScheduleId
  module?: ScheduleId | null
  case_people: ScheduleId
  timing_strategies: ScheduleId[]
  test_envs: number[]
  case_types: number[]
  execution_scenes?: string[]
  execution_scope?: string
  status?: number
  is_notice?: number
  notice_group?: ScheduleId | null
  fail_notice?: number
  api_concurrency_limit?: number | null
  report_retention_policy?: string
}
export type ScheduledTaskUpdate = Partial<ScheduledTaskCreate> & { id: ScheduleId }
export interface ScheduledTaskSaved extends Required<ScheduledTaskCreate> {
  id: number
  task_group: number | null
  task_group_revision: number | null
  update_user: number | null
  diagnostic_file_path: string | null
  create_time: string
  update_time: string
}
export interface ScheduledTaskRow extends Omit<ScheduledTaskSaved, 'project_product' | 'module' | 'case_people' | 'timing_strategies' | 'notice_group' | 'update_user'> {
  project_product: ProductCatalogRecord
  module: ModuleSavedRecord | null
  case_people: UserSavedRecord
  timing_strategies: SystemTimeSaved[]
  notice_group: NoticeGroupRecord | null
  update_user: UserReference | null
  task_group_name?: string | null
  task_group_member_id: ScheduleId | null
}

export interface ScheduledTaskTrigger {
  test_suite_id: ScheduleId
  test_suite_ids: ScheduleId[]
  test_envs: number[]
  temporary_test_env_override: boolean
  api_concurrency_limit: number | null
}

export interface ScheduledTaskSelectionQuery extends SchedulePageQuery {
  task_id: ScheduleId
  case_id?: ScheduleId
  case_name?: string
  module_id?: ScheduleId
  module_ids?: string
  case_types?: string | number[]
  scenario_tags?: string | string[]
}
export interface ScheduledTaskSelectionSummary {
  selected_count: number
  counts_by_case_type: Record<string, number>
  counts_by_module: Array<{ module_id: number | null; module_name: string; count: number }>
  excluded_counts: Record<string, number>
  required_tags: string[]
}

export interface ScheduleFireQuery extends SchedulePageQuery {
  id?: ScheduleId
  task?: ScheduleId
  task_name?: string
  time_task?: ScheduleId
  status?: string
  status__in?: string
  source_type?: number
  source_type__in?: string
  create_time__gte?: string
  create_time__lte?: string
  planned_at__gte?: string
  planned_at__lte?: string
}
export interface ScheduleFireRow {
  id: ScheduleId
  task: ScheduledTaskSaved | null
  time_task: SystemTimeSaved | null
  test_suite: TestSuiteSavedRecord | null
  group_execution: ScheduleId | null
  task_name: string | null
  fire_key: string | null
  time_task_label: string | null
  source_type: number
  source_type_name: string
  status: number
  status_name: string
  planned_at: string | null
  fired_at: string | null
  trigger_node: string | null
  dispatcher_node: string | null
  create_time: string
  update_time: string
  error_message: string | null
  extra_data: JsonObject
}
export interface SystemJobQuery extends SchedulePageQuery {
  key?: string
  name?: string
  cron?: string
  description?: string
  source_type__in?: string
  latest_status__in?: string
  latest_error_message?: string
}
export interface SystemJobRow {
  key: string
  name: string
  description: string
  cron: string
  next_fire_at: string | null
  source_type: number
  source_type_name: string
  latest_fire: Pick<ScheduleFireRow, 'id' | 'planned_at' | 'fired_at' | 'status' | 'status_name' | 'error_message' | 'extra_data'> | null
}
export interface SystemJobTrigger { fire_id: ScheduleId; status: number }

export interface UpcomingScheduledTask {
  id: number
  name: string
  test_envs: number[]
  execution_scenes: string[]
  execution_scope: string
  project_product: { id: number; name: string; project: { id: number; name: string } }
  timing_strategies: Array<{ id: number; name: string; cron: string }>
  case_people: { id: number; name: string }
  next_run_at: string
  next_run_time: string
  seconds_until_run: number
  latest_result_status: number | null
}
