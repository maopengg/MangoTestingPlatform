import type { JsonObject } from '@/types/apitest/case'

export interface PerfRunQuery {
  id?: number | string
  name?: string
  status?: string
  status__in?: string
  verdict?: string
  verdict__in?: string
  scenario?: number
  project_product?: number
  module?: number
  test_env?: number
  page?: number
  pageSize?: number
}

export type PerfNumber = number | string | null
export type PerfTiming = Partial<Record<'dns_ms' | 'connect_ms' | 'tls_ms' | 'ttfb_ms' | 'download_ms', number | null>>
export type PerfCounters = Record<'request_count' | 'failure_count' | 'iteration_count' | 'dropped_count' |
  'response_time_sum_ms' | 'bytes_sent' | 'bytes_received' | 'connection_count' | 'connect_error_count', number>
export type PerfSummary = Partial<Record<keyof PerfCounters | 'min_ms' | 'max_ms' | 'avg_ms' |
  'p50_ms' | 'p90_ms' | 'p95_ms' | 'p99_ms' | 'rps' | 'max_rps' | 'actual_peak_rps' | 'actual_peak_concurrency' |
  'peak_generator_cpu_percent' | 'peak_generator_memory_bytes' | 'peak_event_loop_lag_ms', PerfNumber>> &
  { timing_breakdown?: PerfTiming }

interface PerfRunProduct { id: number; name: string }
interface PerfRunModule extends PerfRunProduct { full_path: string }
interface PerfCaptureFlags { request: boolean; response: boolean }

export interface PerfRunRow {
  id: number
  scenario: number
  name: string
  status: string
  verdict: string
  created_by: number | null
  creator_name?: string | null
  project_product: PerfRunProduct
  module: PerfRunModule | null
  module_full_path: string
  test_env: number
  test_env_title: string
  engine: 'k6'
  engine_version: string
  schema_version: number
  snapshot_hash: string
  requested_node_count: number
  actual_node_count: number
  peak_target_users: number
  duration_seconds: number
  execution_policy: {
    mode?: 'auto' | 'specified'
    specified_executor_fingerprints?: string[]
    min_ready_nodes?: number
    capacity_safety_factor?: number
    node_failure_policy?: 'strict' | 'continue'
    capture?: PerfCaptureFlags
  }
  schedule_at: string | null
  started_at: string | null
  finished_at: string | null
  stop_requested_at: string | null
  error_code: string | null
  error_message: string | null
  remark: string | null
  revision: number
  create_time: string
  update_time: string
}

export interface PerfRunDetail extends PerfRunRow { summary: PerfSummary }
export type PerfRunOverview = Pick<PerfRunDetail, 'id' | 'name' | 'status' | 'verdict' | 'project_product' |
  'module' | 'summary' | 'requested_node_count' | 'actual_node_count' | 'peak_target_users' | 'duration_seconds' |
  'started_at' | 'finished_at' | 'revision' | 'test_env' | 'test_env_title' | 'engine' | 'engine_version' |
  'remark' | 'error_code' | 'error_message'> & {
  scenario_id: number
  creator_name: string
  capture: PerfCaptureFlags
}

export interface PerfRunDispatch { run_id: number; status: string }
export interface PerfRunStatusAck { id: number; status: string }

export interface PerfLoadPoint {
  users?: number | null
  rate?: number | null
  iterations_per_second?: number | null
}
export interface PerfMetricQuery {
  cursor?: string
  max_points?: number
  scope_type?: 'global' | 'request' | 'stage' | 'node'
  scope_key?: string
}
export interface PerfMetricPoint extends PerfCounters {
  id: number
  node_id: number
  sequence: number
  window_start: string
  window_seconds: number
  scope_type: string
  scope_key: string
  stage_key: string
  target_load: PerfLoadPoint
  actual_load: PerfLoadPoint
  min_response_time_ms: number | null
  max_response_time_ms: number | null
  timing_breakdown: PerfTiming
  generator_metrics: {
    cpu_percent?: number | null
    memory_bytes?: number | null
    network_sent_bytes?: number | null
    network_received_bytes?: number | null
    outbox_items?: number
    event_loop_lag_ms?: number | null
  }
}
export interface PerfMetricPage {
  run_id: number
  cursor: string
  server_time: string
  has_more: boolean
  points: PerfMetricPoint[]
  run_status: string
  verdict: string
  revision: number
}
export type PerfRequestSummary = Record<'avg_ms' | 'min_ms' | 'max_ms' | 'p50_ms' | 'p90_ms' |
  'p95_ms' | 'p99_ms' | 'rps' | 'max_rps', PerfNumber> &
  Pick<PerfCounters, 'request_count' | 'failure_count' | 'bytes_sent' | 'bytes_received'> & {
  id: number
  run: number
  step_key: string
  request_name: string
  method: string
  url_path: string
  histogram: string
  create_time: string
  update_time: string
}
export interface PerfRunStage {
  stage_key: string
  stage_name: string
  sort: number
  target_load: PerfLoadPoint
  actual_load: PerfLoadPoint
  duration_seconds: number
  request_count: number
  failure_count: number
  avg_ms: number | null
  p95_ms: number | null
  p99_ms: number | null
  rps: number | null
}
export interface PerfRunNode {
  id: number
  run: number
  node_key: string
  shard_index: number
  shard_count: number
  executor_fingerprint: string | null
  target_executor_connection: number | null
  actual_executor_connection: number | null
  executor_task: number | null
  status: string
  control_revision: number
  capacity_type: string
  reserved_value: number | string
  reservation_status: string | null
  lease_token_hash: string
  lease_expires_at: string | null
  ready_at: string | null
  started_at: string | null
  finished_at: string | null
  last_heartbeat_at: string | null
  last_metric_at: string | null
  clock_offset_ms: number | null
  engine_pid: number | null
  engine_version: string
  error_code: string | null
  error_message: string | null
  capture: { status?: string; message?: string; bytes?: number }
  create_time: string
  update_time: string
}
export interface PerfValidityResult {
  gate_key: string
  name: string
  status: string
  invalidating: boolean
  actual_value: number | null
  required_value: number | null
  detail: JsonObject
}
export interface PerfThreshold {
  threshold_name: string
  scope_type: string
  step_key: string
  metric: string
  operator: string
  threshold_value: number | null
  actual_value: number | null
  passed: boolean
  severity: string
  evaluated_at: string
  detail: { sample_count: number }
}
export interface PerfRunError {
  id: number
  step_key: string
  fingerprint: string
  error_type: string
  error_code: string
  message_template: string
  count: number
  first_seen_at: string
  last_seen_at: string
  node_count: number
  samples: Array<{
    sample_key: string
    occurred_at: string
    step_key: string
    error_type: string
    error_code: string
    message: string
    request_summary: JsonObject
    response_status: number | null
    response_excerpt: string
    elapsed_ms: number | null
  }>
}
export type PerfRunComparison = { available: false; metrics: [] } | {
  available: true
  baseline_run_id: number
  compatible: boolean
  same_snapshot: boolean
  metrics: Array<{ metric: string; current: number; baseline: number; delta: number; delta_percent: number | null }>
}
