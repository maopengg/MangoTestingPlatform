import type { PerfCapacityDefaults, PerfCapacityExecutor, PerfCapacityOverview } from '@/api/perf/capacity'

export type CapacityValues = PerfCapacityDefaults
export type CapacityExecutor = Pick<PerfCapacityExecutor, 'fingerprint' | 'executor_name' |
  'online' | 'engine_version' | 'safe_vus' | 'safe_rps' | 'reserved_vus' | 'reserved_rps' |
  'available_vus' | 'available_rps'> & { engine: string }
export type CapacityOverview = {
  summary: Omit<PerfCapacityOverview['summary'], 'calibrated_count'>
  defaults: CapacityValues
  rows: CapacityExecutor[]
}
