import type { ActuatorConfig, ActuatorRecord } from '@/api/system/execution/actuator-types'

export interface ActuatorRow extends ActuatorRecord { type?: string }
export interface ActuatorDraft extends Omit<ActuatorConfig, 'ui' | 'pytest'> {
  ui: Omit<ActuatorConfig['ui'], 'web_h5' | 'web_parallel' | 'ui_queue_size'> & {
    web_h5: string | undefined
    web_parallel: number | undefined
    ui_queue_size: number | undefined
  }
  pytest: { pytest_parallel: number | undefined; pytest_queue_size: number | undefined }
}
export interface ConfigHandle {
  open(record: ActuatorRecord): void
  close(): void
}
