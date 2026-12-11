import type { NotificationLevel } from './notification-level.generated'

export const feedbackKinds = ['task.result', 'task.progress', 'legacy.result', 'operation.progress', 'executor.state', 'notice'] as const
export type FeedbackKind = typeof feedbackKinds[number]
export type FeedbackLevel = NotificationLevel
export interface FeedbackEvent {
  schema_version: 1
  event_id: string
  recipient_id: string
  kind: FeedbackKind
  level: FeedbackLevel
  resource_key: string
  revision: number
  title: string
  summary: string
  status: string
  task_id: string | null
  task_type: string
  task_name?: string
  task_type_label?: string
  business_id: string | null
  business_type: string
  duration_seconds: number | null
  subscription_key?: string
  notification_enabled?: boolean
}
export interface FeedbackPacket {
  level?: NotificationLevel | null
  message_id?: string
  code?: number
  msg?: string
  connection_id?: string
  feedback?: unknown
  data?: { func_name?: string; func_args?: unknown } | null
}
