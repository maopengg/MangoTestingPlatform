import type { UiElementAiState } from './element-types'

type ElementId = number | string
type ElementKey = { element_id: ElementId; id?: ElementId } | { id: ElementId; element_id?: ElementId }
export type UiElementAiQuery = ElementKey & { test_env?: ElementId | null }
export type UiElementAiHistoryQuery = UiElementAiQuery & { page?: number; pageSize?: number }

export type UiElementSnapshotQuery = { element_id: ElementId } &
  ({ snapshot_id: ElementId; id?: ElementId } | { id: ElementId; snapshot_id?: ElementId })
export type UiElementHealQuery = { element_id: ElementId } &
  ({ record_id: ElementId; id?: ElementId } | { id: ElementId; record_id?: ElementId })

export interface UiElementHistoryPage<T> {
  items: T[]
  count: number
  page: number
  pageSize: number
}

interface UiElementHistoryRecord {
  id: number
  element_id: number
  test_env: number
  source: number
  status: number
  create_time: string
  update_time: string
}

export interface UiElementSnapshot extends UiElementHistoryRecord {
  url: string
  title: string
  exp: number
  loc: string
  sub: number | null
  match_count: number
  element_text: string
  element_role: string | null
  element_name: string
  element_placeholder: string
}

export interface UiElementSnapshotDetail extends UiElementSnapshot {
  page_id: number
  project_product_id: number
  frame_url: string
  element_tag: string | null
  element_type: string | null
  element_value: string
  element_attributes: Record<string, unknown>
  element_rect: Record<string, unknown>
  element_css: Record<string, unknown>
  outer_html: string | null
  parent_html: string | null
  nearby_html: string | null
  page_dom_digest: Record<string, unknown>
  accessibility_digest: Record<string, unknown>
  screenshot_path: string | null
  html_hash: string
  locator_hash: string
  schema_version: number
  frame_path: Record<string, unknown>
  executor_task_id: number | null
  trace_id: string | null
}

export interface UiElementHealRecord extends UiElementHistoryRecord {
  confidence: number
  applied: boolean
  selected_exp: number | null
  selected_loc: string
  selected_sub: number | null
  failed_reason: string
  error_message: string
  page_url: string
}

interface UiElementHealSuggestion extends UiElementHealRecord {
  candidates: Array<Record<string, unknown>>
  ai_prompt_summary: Record<string, unknown>
}

export interface UiElementHealDetail extends UiElementHealSuggestion {
  page_id: number
  project_product_id: number
  snapshot_id: number | null
  failed_exp: number | null
  failed_loc: string
  failed_sub: number | null
  current_context: Record<string, unknown>
  ai_response: Record<string, unknown>
  applied_by_id: number | null
  applied_time: string | null
  executor_task_id: number | null
  trace_id: string | null
  base_locator_version: number | null
  applied_locator_version: number | null
  result_screenshot_path: string | null
}

export interface UiElementAiInfo {
  element: UiElementAiState
  latest_heal_record: UiElementHealSuggestion | null
  statistics: {
    snapshot_count: number
    heal_record_count: number
    pending_suggestion_count: number
    applied_count: number
  }
}

export interface UiElementSnapshotRequest {
  element: ElementId
  test_env: ElementId | null
  [field: string]: unknown
}

export type UiElementLocatorRecommendationRequest = {
  location_description?: string
  surrounding_text?: string
} & ({
  snapshot_id: string
} | {
  page_id?: ElementId
  workspace_id?: string
  context: Record<string, unknown>
  existing_locators?: Array<{ loc: string; exp?: number | null; sub?: number | string | null }>
})

export interface UiElementLocatorRecommendation {
  snapshot_id: string
  batch: number
  has_more: boolean
  expires_in: number
  candidates: Array<{
    candidate_id: string
    exp: number
    loc: string
    strategy: string
    source: 'ai_recommendation'
    reason: string
    confidence: number
    verified: false
    count: number
  }>
  diagnostics: {
    generated_count: number
    available_count: number
    invalid_count: number
    duplicate_count: number
    ai_reason: string
    model_attempts: number
    message: string
  }
}
