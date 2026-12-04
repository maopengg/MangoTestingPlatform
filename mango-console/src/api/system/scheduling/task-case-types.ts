import type { ApiOption } from '@/api/option-response'
import type { ScheduleId, SchedulePageQuery, ScheduledTaskSaved } from './task-types'

export interface ScheduledCaseQuery extends SchedulePageQuery {
  task_id?: ScheduleId
  type?: ScheduleId
  project_product_id?: ScheduleId
  module_id?: ScheduleId
  case_people_id?: ScheduleId
  case_name?: string
  case_ids_only?: 1 | '1'
  version_policy?: string
}
export interface ScheduledCaseIdRow { case_id: ScheduleId; type: number }
export interface ScheduledCaseVersionSelection { case_id: ScheduleId; case_release_id: ScheduleId }
export interface ScheduledCaseCreate {
  task: ScheduleId
  type: number
  ui_case?: ScheduleId[]
  api_case?: ScheduleId[]
  api_case_items?: ScheduledCaseVersionSelection[]
  pytest_case?: ScheduleId[]
}
export interface ScheduledCaseBindingResult {
  created_ids: ScheduleId[]
  updated_ids: ScheduleId[]
  skipped_ids: ScheduleId[]
  created_count: number
  updated_count: number
  skipped_count: number
}
export interface ScheduledCaseSaved {
  id: number
  task: number
  type: number
  ui_case: number | null
  api_case: number | null
  pytest_case: number | null
  api_case_revision: number | null
  api_case_release: number | null
  update_user: number | null
  version_policy: string
  bound_checksum: string | null
  bound_at: string | null
  create_time: string
  update_time: string
}
export type ScheduledCaseUpdate = Partial<Omit<ScheduledCaseSaved, 'create_time' | 'update_time' | 'id'>> & { id: ScheduleId }
interface ScheduledCaseReference {
  id: ScheduleId
  name: string
  level?: number
  scenario_type?: string
  scenario_layer?: string
  scenario_tags?: string[]
}
export interface ScheduledCaseRow extends Omit<ScheduledCaseSaved, 'task' | 'ui_case' | 'api_case' | 'pytest_case'> {
  task: ScheduledTaskSaved
  ui_case: ScheduledCaseReference | null
  api_case: ScheduledCaseReference | null
  pytest_case: ScheduledCaseReference | null
  api_case_version_label: string | null
  api_case_revision_no: number | null
  update_user_name: string | null
}
export interface ScheduledCaseOptionFilters {
  case_name?: string
  levels?: string
  scenario_layers?: string
  scenario_types?: string
  level?: string
  level__in?: string
  scenario_layer?: string
  scenario_layer__in?: string
  scenario_type?: string
  scenario_type__in?: string
  scenario_tags?: string
  scenario_tags__in?: string
}
export interface ScheduledCaseOption extends ApiOption {
  module: { id: number; name: string; full_path: string } | null
  publication_status?: 'prepublished' | 'unpublished' | 'published'
  current_revision_id?: number | null
  current_revision_no?: number | null
  published_release_id?: number | null
  published_revision_id?: number | null
  published_version_label?: string | null
  has_unpublished_changes?: boolean
  release_options?: Array<{
    release_id: number
    revision_id: number
    revision_no: number
    version_label: string
    status: string
    is_current: boolean
  }>
}
