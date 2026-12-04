import type { UserReference } from '@/api/user/profile-types'
import type { UiPageId, UiPageSaved } from './page'

export interface UiElementQuery {
  id?: UiPageId
  page_id?: UiPageId
  category?: string
  name?: string
  page?: number
  pageSize?: number
}

export type UiElementCategoryQuery = { page_id: UiPageId; id?: UiPageId } | { id: UiPageId }

export interface UiElementCategoryRecord {
  key: string
  title: string
  count: number
  pending_heal_count: number
  no_snapshot_count: number
}

export interface UiElementIdentityQuery {
  page_id: UiPageId
  name: string
  category: string
  current_id?: UiPageId | null
}

export interface UiElementIdentityResult {
  exists: boolean
  action: 'create' | 'update'
  match_count: number
  element: {
    id: number
    page_id: number
    name: string
    category: string
    is_current: boolean
  } | null
}

export interface UiElementEventParameter {
  f: string
  n?: string
  p?: string
  d?: boolean
  v: unknown
}

type UiElementExpectedEvent =
  | { ope_key: string; ope_value: UiElementEventParameter[] }
  | { ope_key?: never; ope_value?: never }

export interface UiElementNameRecord {
  id: number
  name: string
  category: string
  prompt: string | null
  location_description: string | null
  surrounding_text: string | null
  expected_event: UiElementExpectedEvent
  exp: number | null
  loc: string | null
  sub: number | null
  exp2: number | null
  loc2: string | null
  sub2: number | null
  exp3: number | null
  loc3: string | null
  sub3: number | null
  latest_match_count: number | null
  latest_element_text: string | null
  latest_runtime_time: string | null
  latest_runtime_snapshot: Record<string, unknown>
}

export interface UiElementSaved extends UiElementNameRecord {
  page: number
  update_user: number | null
  sleep: number | null
  is_iframe: number | null
  ai_heal_status: number
  ai_last_heal_time: string | null
  ai_last_snapshot_time: string | null
  ai_stable_pass_count: number
  locator_version: number
  frame_path: { schema_version?: number; frames?: unknown[] }
  create_time: string
  update_time: string
}

export interface UiElementRecord extends Omit<UiElementSaved, 'page' | 'update_user'> {
  page: UiPageSaved
  update_user: UserReference | null
}

export interface UiElementCreate extends Partial<Pick<UiElementSaved,
  'exp' | 'loc' | 'sub' | 'exp2' | 'loc2' | 'sub2' | 'exp3' | 'loc3' | 'sub3' |
  'prompt' | 'location_description' | 'surrounding_text' | 'sleep' | 'is_iframe' | 'expected_event'
>> {
  page: UiPageId
  name: string
  category: string
  frame_path?: UiElementSaved['frame_path'] | unknown[]
}

export type UiElementUpdate = Partial<UiElementCreate> & { id: UiPageId }

export type UiElementScanMode = 'quick' | 'deep' | 'region'

export interface UiElementCheckRequest {
  element_id: UiPageId
  test_env?: UiPageId | null
  workspace_id?: string | null
  check_mode?: 'normal' | 'deep'
  runtime_variables?: Record<string, unknown> | null
}

export interface UiElementCheckResult {
  client: string
  check_id: string
  workspace_id: string | null
  actuator_username: string
  check_mode: 'normal' | 'deep'
  task_id: number | string | null
  task_status: string | null
}

export interface UiElementScanResult {
  task_id: number | string
  task_status: string
  workspace_id: string
  scan_mode: UiElementScanMode
}

export type UiElementAiState = Omit<UiElementSaved,
  'page' | 'update_user' | 'create_time' | 'update_time' | 'is_iframe' | 'sleep' |
  'prompt' | 'location_description' | 'surrounding_text' | 'expected_event'
>
