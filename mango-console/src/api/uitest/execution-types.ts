import type { UiAuthCacheConfig } from './auth-config-types'
import type { UiElementEventParameter } from './element-types'

export interface UiStepDebugControl {
  close_after_execution: boolean
  before_wait_seconds: number
  after_wait_seconds: number
  close_live_after_execution: boolean
}

interface UiRuntimeFlow {
  id: number
  type: number | null
  children: UiRuntimeFlow[]
}

interface UiExecutionElement {
  id: number
  element_id: number | null
  type: number
  name: string | null
  category: string | null
  ai_heal_status: number
  element_version: number | null
  description_template: string | null
  page_url: string | null
  frame_path: Array<Record<string, unknown>>
  collect_snapshot: boolean
  elements: Array<{
    exp: number | null
    loc: string
    sub: number | null
    is_iframe: number | null
    prompt: string | null
    slot: number | null
    is_placeholder: boolean
  }>
  sleep: number | null
  ope_key: string | null
  ope_value: UiElementEventParameter[]
  sql_execute: Array<Record<string, unknown>> | null
  custom: Array<Record<string, unknown>> | null
  condition_value: Record<string, unknown> | null
  func: string | null
  precondition: Record<string, unknown> | null
  postcondition: Record<string, unknown> | null
}

interface UiPageStepExecution {
  id: number
  name: string
  project_product: number
  project_product_name: string
  module_name: string
  test_env: number | null
  type: number
  url: string
  switch_step_open_url: boolean
  error_retry: number | null
  element_list: UiExecutionElement[] | UiExecutionElement
  environment_config: { id: number; test_object_value: string; target_config: Record<string, unknown> | null }
  public_data_list: Array<{
    id: number | null
    type: number
    key: string
    value: string
    datasource_alias: number | null
  }>
  flow_data: UiRuntimeFlow | null
  step_control: UiStepDebugControl
  is_auth_step: boolean
  config_version: number
  goal: string | null
  entry_criteria: Record<string, unknown> | null
  success_criteria: Record<string, unknown> | null
  healing_enabled: boolean
  healing_policy: Record<string, unknown>
}

export interface UiDebugPageStepExecution extends UiPageStepExecution {
  send_user: string
  workspace_id: string | null
  slot_id: string | null
  executor_connection_id: string | null
  ui_auth_cache: UiAuthCacheConfig | null
  task_id?: number | string
  task_status?: string
}

export interface UiCasePageStepExecution extends UiPageStepExecution {
  execution_id: string | null
  case_steps_id: number | null
  case_data: Array<{
    type: number
    ope_key: string | null
    page_step_details_id: number
    page_step_details_data: unknown[] | null
    page_step_details_name: string | null
    condition_value: Record<string, unknown> | null
  }>
}
