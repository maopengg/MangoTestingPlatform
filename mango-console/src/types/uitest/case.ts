export interface UiCaseFrontCustomItem {
  key: string
  value: unknown
  test_envs?: Array<number | string>
}

export type UiCaseFrontSqlItem = {
  sql: string | Record<string, unknown>
  key_list?: string | string[] | null
  datasource_alias?: number | string | null
  test_envs?: Array<number | string>
}

export type UiCasePosteriorSqlItem = {
  sql: string | Record<string, unknown>
  datasource_alias?: number | string | null
  test_envs?: Array<number | string>
}

export interface UiStepCondition {
  type: 'url_path' | 'page_title' | 'visible_text' | 'element_state'
  matcher: 'equals' | 'contains' | 'starts_with' | 'regex' | 'count_gte' | 'visible' | 'hidden' | 'enabled' | 'editable' | 'checked'
  expected?: unknown
  element_id?: number | string
  count?: number
}

export interface UiStepConditionGroup {
  operator: 'all' | 'any'
  conditions: UiStepCondition[]
}

export interface UiStepHealingPolicy {
  mode: 'off' | 'suggest_only' | 'execute_low_risk'
  total_timeout_seconds: number
  max_model_calls: number
  max_patch_actions: number
  max_recovery_rounds: number
  allowed_actions: string[]
  auto_writeback: boolean
  auto_writeback_min_confidence: number
}
