import type { ScheduleId, SchedulePageQuery } from './task-types'
import type { TaskGroupRecentResult } from './tasks'

interface Named { id: number; name: string }
export interface ScheduledModule extends Named {
  full_path: string
  parent_id: number | null
  level: number | null
}
export interface ModuleTaskInput {
  task_id?: number | null
  name?: string
  module_id: ScheduleId
  test_envs: number[]
  case_types: number[]
  execution_scenes: string[]
  timing_strategies: ScheduleId[]
  api_concurrency_limit?: number | null
  is_notice?: number
  notice_group?: ScheduleId | null
  fail_notice?: number
  case_people?: ScheduleId | null
  status?: number
}
export interface ModuleTaskRecord extends Required<ModuleTaskInput> {
  task_id: number
  name: string
  module_id: number
  module_full_path: string
  module: ScheduledModule
  execution_scope: string
  update_user_name: string | null
  update_time: string
}
export interface ModuleConfiguration {
  project_product_id: number
  modules: ScheduledModule[]
  items: ModuleTaskRecord[]
}
export interface ModuleConfigurationReplace {
  create_count: number
  update_count: number
  delete_count: number
  disabled_count: number
}
export interface ModuleTasksCreated {
  create_count: number
  delete_count: number
  items: ModuleTaskRecord[]
}
export interface ModuleTaskUpdated { item: ModuleTaskRecord; delete_count: number }

export interface TaskGroupQuery extends SchedulePageQuery {
  project_product_id?: ScheduleId
  module_ids?: ScheduleId[] | string
  name?: string
  test_envs?: ScheduleId[] | string
  case_types?: ScheduleId[] | string
  execution_scenes?: string[] | string
  status?: ScheduleId
  is_notice?: ScheduleId
  sync_status?: string
}
export interface TaskGroupCreate {
  project_product_id: ScheduleId
  name: string
  module_ids: ScheduleId[]
  timing_strategies: ScheduleId[]
  test_envs: number[]
  case_types: number[]
  execution_scenes: string[]
  case_people: ScheduleId
  status?: number
  is_notice?: number
  notice_group?: ScheduleId | null
  fail_notice?: number
  task_name_template?: string
  new_task_report_retention_policy?: string
}
export type TaskGroupUpdate = Omit<TaskGroupCreate, 'project_product_id'> & { id: ScheduleId; project_product_id?: ScheduleId }
export type TaskGroupPreviewRequest = TaskGroupCreate & { id?: ScheduleId }

export interface TaskGroupRecord extends Omit<Required<TaskGroupCreate>, 'project_product_id' | 'module_ids' | 'timing_strategies' | 'case_people' | 'notice_group' | 'new_task_report_retention_policy'> {
  id: number
  project_product: Named & { project: Named }
  timing_strategies: Array<Named & { cron: string }>
  case_people: Named
  notice_group: Named | null
  revision: number
  sync_status: string
  module_count: number
  enabled_task_count: number
  update_user_name: string | null
  update_time: string | null
}
export interface TaskGroupPage {
  items: Array<TaskGroupRecord & { recent_results: TaskGroupRecentResult[] }>
  count: number
  page: number
  page_size: number
}
export interface TaskGroupMember {
  id: number
  module: ScheduledModule
  task_id: number | null
  task_name: string
  child_enabled: boolean
  effective_enabled: boolean
  sync_status: string
  sync_error: string
  synced_revision: number
}
export interface TaskGroupDetail extends TaskGroupRecord { members: TaskGroupMember[] }
export interface TaskGroupSyncCounts { create_count: number; update_count: number; remove_count: number }
export interface TaskGroupPreview extends TaskGroupSyncCounts {
  rows: Array<{ action: 'create' | 'update' | 'remove'; module_id: number; module_full_path: string; task_name: string }>
}
export interface TaskGroupSaved extends TaskGroupSyncCounts { item: TaskGroupRecord }
export interface TaskGroupTrigger { task_count: number; execution_count: number; generated_count: number; failed_count: number }
export interface TaskGroupLatestExecution {
  id: ScheduleId
  test_env: number
  planned_at: string
  task_group_name: string
  notice_group__name: string | null
}
