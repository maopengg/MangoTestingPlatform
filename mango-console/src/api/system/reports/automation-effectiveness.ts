import { get, post } from '@/api/http'
import type { EffectivenessAiResponse, EffectivenessOverviewResponse } from './effectiveness-types'

export interface EffectivenessQuery {
  start_date?: string
  end_date?: string
  project_product_id?: number | string
  project_id?: number | string
  task_id?: number | string
  module_id?: number | string
  test_env?: string | number | Array<string | number>
  test_env__in?: string
  execution_scene?: string | string[]
  execution_scene__in?: string
  execution_scope?: string | string[]
  execution_scope__in?: string
}
export interface EffectivenessAiContext {
  project_product: string; period: string; comparison_period: string
  environment: string; task_type: string; coverage_scope: string
}
export interface EffectivenessAiRequest {
  overview: Partial<EffectivenessOverviewResponse> & Record<string, unknown>
  context: EffectivenessAiContext
  force: boolean
  mode?: 'insights'
  insight_keys?: string[]
}
export function getAutomationEffectivenessOverview(data: EffectivenessQuery, silentError = false) {
  return get<EffectivenessOverviewResponse>({
    url: 'system/test/suite/effectiveness/overview',
    data: () => data,
    silentError,
  })
}

export function postAutomationEffectivenessCacheClear() {
  return post<null>({
    url: 'system/test/suite/effectiveness/cache/clear',
  })
}

export function postAutomationEffectivenessAiSummary(data: EffectivenessAiRequest) {
  return post<EffectivenessAiResponse>({
    url: 'system/test/suite/effectiveness/ai-summary',
    data,
    silentError: true,
  })
}
