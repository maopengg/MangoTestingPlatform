import { deleted, get, post } from '@/api/http'

export type UiLiveWorkspaceType = 'element_workspace' | 'page_step_workspace'
export type UiLiveExecutionType = UiLiveWorkspaceType | 'ui_case' | 'page_step_debug' | 'element_check'

interface UiLiveSessionRequest {
  execution_type: UiLiveExecutionType
  execution_id: string | number
  resource_id?: string | number
  read_only: boolean
  actuator_username?: string
}

interface UiLiveSlot {
  slot_id: string
  idle_deadline: number
  idle_timeout_seconds: number
}

interface UiLiveSessionCreated extends UiLiveSlot {
  stream_id: string
  status: 'created'
  subscribe_url: string
  config: { fps: number; quality: number; max_width: number; max_height: number }
}

interface UiLiveOccupancy {
  active_user_count: number
  max_user_count: number
  available_user_count: number
}

interface UiLiveActuator extends UiLiveOccupancy {
  username: string
  name: string
  ip: string | null
  connection_id: string
  is_open: boolean
  web_live_stream_supported: boolean
  is_owner: boolean
  last_seen_at: string | null
  is_full: boolean
  users: Array<{
    user_id: number
    username: string
    runtime_type: string
    idle_deadline: number | null
  }>
}

type UiLiveWorkspaceState = 'initializing' | 'ready' | 'failed' | 'closed'

interface UiLiveWorkspace extends UiLiveSlot, UiLiveOccupancy {
  workspace_id: string
  workspace_type: UiLiveWorkspaceType
  resource_id: number
  test_env: number
  execution_type: UiLiveWorkspaceType
  execution_id: string
  client: string
  executor_username: string
  actuators: UiLiveActuator[]
  reused: boolean
  keep_alive_seconds: number
  status: UiLiveWorkspaceState
  message: string
}

type UiLiveWorkspaceCreateResult =
  | UiLiveWorkspace
  | { status: 'select_actuator'; actuators: UiLiveActuator[]; msg: string }

type UiLiveWorkspaceCloseResult =
  | { workspace_id: string; status: 'closed' | 'closing' }
  | { workspace_id: string; status: 'detached'; keep_alive_seconds: number }

interface UiLiveWorkspaceStatus {
  workspace_id: string
  status: UiLiveWorkspaceState
  message: string
  executor_username?: string
  idle_deadline?: number
  updated_at?: string
}

export function createUiLiveStreamSession(
  executionType: UiLiveExecutionType,
  executionId: string | number,
  options: { resourceId?: string | number; readOnly?: boolean; actuatorUsername?: string } = {}
) {
  return post<UiLiveSessionCreated>({
    url: '/ui/live-stream/session',
    data: () => {
      const params: UiLiveSessionRequest = {
        execution_type: executionType,
        execution_id: executionId,
        resource_id: options.resourceId,
        read_only: Boolean(options.readOnly),
      }
      if (options.actuatorUsername) params.actuator_username = options.actuatorUsername
      return params
    },
    silentError: true,
  })
}

export function startUiLiveStreamSession(streamId: string, readyTicket: string) {
  return post<{ stream_id: string; status: 'waiting_publisher' }>({
    url: `/ui/live-stream/session/${streamId}/start`,
    data: () => ({ ready_ticket: readyTicket }),
    silentError: true,
  })
}

export function closeUiLiveStreamSession(streamId: string, silentError = false) {
  return deleted<{ stream_id: string; status: 'closed' }>({
    url: `/ui/live-stream/session/${streamId}`,
    silentError,
  })
}

export function createUiLiveWorkspace(data: {
  workspace_type: UiLiveWorkspaceType
  resource_id: string | number
  test_env: string | number
  actuator_username?: string
}) {
  return post<UiLiveWorkspaceCreateResult>({
    url: '/ui/live-stream/workspace',
    data: () => data,
    // 工作区面板会根据 silent 参数决定是否提示，避免请求层和组件层重复报错。
    silentError: true,
  })
}

export function closeUiLiveWorkspace(workspaceId: string, force = false) {
  return deleted<UiLiveWorkspaceCloseResult>({
    url: `/ui/live-stream/workspace/${workspaceId}`,
    data: () => ({ force }),
    silentError: true,
  })
}

export function getUiLiveWorkspaceStatus(workspaceId: string) {
  return get<UiLiveWorkspaceStatus>({
    url: `/ui/live-stream/workspace/${workspaceId}`,
    silentError: true,
  })
}
