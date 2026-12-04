export interface ActuatorRecord {
  id: number
  name: string
  username: string
  ip: string | null
  is_open: boolean
  debug: boolean
  web_live_stream_supported: boolean
  connection_id: string
  last_seen_at: string
  is_owner: boolean
  active_user_count: number
  max_user_count: number
  available_user_count: number
  is_full: boolean
  users: Array<{
    user_id: number
    username: string
    runtime_type: string
    idle_deadline: number | null
  }>
}

export interface CurrentActuatorStatus {
  online: boolean
  actuator: ActuatorRecord | null
  available_actuators: ActuatorRecord[]
  is_open: boolean
  debug: boolean
  last_seen_at: string | null
}

export interface ActuatorConnectionRecord {
  user_id: number
  username: string
  connection_id: string
  client_type: number
  service_instance: string
  last_seen_at: string
}

export interface ActuatorRuntimeChange {
  user_id: number
  username: string
}

export interface ActuatorConfig {
  server: { host: string; ws: string; proxy_url: string; username: string }
  ui: {
    web_type: number
    web_path: string
    web_parallel: number
    ui_queue_size: number
    web_h5: string
    web_max: boolean
    web_recording: boolean
    web_headers: boolean
    web_step_screenshot: boolean
    web_static_cache_enabled: boolean
    web_static_cache_path: string
  }
  pytest: { pytest_parallel: number; pytest_queue_size: number }
  runtime: { is_open: boolean; debug: boolean; web_live_stream_supported: boolean }
}

export type ActuatorConfigUpdate = {
  [Section in keyof ActuatorConfig]?: Partial<ActuatorConfig[Section]>
}

export type ActuatorConfigSnapshot = {
  [Section in keyof ActuatorConfig]?: {
    [Field in keyof ActuatorConfig[Section]]?: ActuatorConfig[Section][Field] | null
  }
}

export interface ActuatorConfigRequest { request_id: string }

export interface ActuatorConfigReceipt {
  status: 'success' | 'failed'
  username: string | null
  message: string
  config: ActuatorConfigSnapshot
}

export type ActuatorConfigResult =
  | { status: 'expired' }
  | { status: 'pending'; username: string }
  | ActuatorConfigReceipt
