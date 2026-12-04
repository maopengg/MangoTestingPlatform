import { get } from '@/api/http'

export interface PerfCapacityDefaults {
  safe_vus: number
  safe_rps: number
  safety_factor: number
}
export interface PerfCapacityExecutor extends PerfCapacityDefaults {
  fingerprint: string
  executor_name: string
  online: boolean
  connection_id: number | null
  last_seen_at: string | null
  engine: 'k6'
  engine_version: string | null
  calibrated: boolean
  calibration_status: string
  reserved_vus: number
  reserved_rps: number
  available_vus: number
  available_rps: number
  max_concurrent_runs: number
  valid_until: string | null
  calibrated_at: string | null
  source: string
}
export interface PerfCapacityOverview {
  summary: {
    executor_count: number
    online_count: number
    calibrated_count: number
    available_vus: number
    available_rps: number
  }
  defaults: PerfCapacityDefaults
  rows: PerfCapacityExecutor[]
}

export const getPerfCapacityOverview = () => get<PerfCapacityOverview>({ url: '/perf/capacity/overview' })
