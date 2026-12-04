import { get } from '@/api/http'
import type {
  EfficiencyCurrent, EfficiencyOptions, EfficiencyOptionsQuery, EfficiencyTiming,
} from './execution-efficiency-types'

export type EfficiencySection = 'queue' | 'timing' | 'anomalies'
export interface EfficiencyQuery {
  section: EfficiencySection
  page: number
  page_size: number
  project_id?: number | string
  project_product_id?: number | string
  module_ids__in?: string | number
  test_env__in?: string
  case_type__in?: string
  task_ids__in?: string
  task_group_ids__in?: string
  report_id?: string
  start_at?: string
  end_at?: string
}
export function getExecutionEfficiency(data: EfficiencyQuery) {
  return get<EfficiencyCurrent | EfficiencyTiming>({ url: 'system/test/suite/execution-efficiency', data: () => data })
}
export function getExecutionEfficiencyOptions(data: EfficiencyOptionsQuery) {
  return get<EfficiencyOptions>({
    url: 'system/test/suite/execution-efficiency/options', data: () => data,
  })
}
