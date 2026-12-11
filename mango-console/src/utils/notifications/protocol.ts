import { feedbackKinds, type FeedbackEvent, type FeedbackPacket } from '@/types/realtime-feedback'
import { NotificationLevelEnum } from '@/types/notification-level.generated'

const object = (value: unknown): value is Record<string, unknown> => Boolean(value && typeof value === 'object' && !Array.isArray(value))
const text = (value: unknown, max: number): value is string => typeof value === 'string' && value.length <= max
const optionalId = (value: unknown) => value === null || (typeof value === 'string' && /^\d+$/.test(value) && value.length <= 64)
export function parseFeedback(value: unknown): FeedbackEvent | null {
  if (!object(value) || value.schema_version !== 1 || !text(value.event_id, 160) || !value.event_id ||
      !text(value.recipient_id, 64) || !/^[1-9]\d*$/.test(value.recipient_id) ||
      !feedbackKinds.some(kind => kind === value.kind) || !Object.values(NotificationLevelEnum).some(level => level === value.level) ||
      !text(value.resource_key, 180) || !value.resource_key || !Number.isSafeInteger(value.revision) || Number(value.revision) < 0 ||
      !text(value.title, 120) || !text(value.summary, 500) || !text(value.status, 32) ||
      !text(value.task_type, 64) || !text(value.business_type, 64) || !optionalId(value.task_id) || !optionalId(value.business_id) ||
      (value.task_name !== undefined && !text(value.task_name, 128)) ||
      (value.task_type_label !== undefined && !text(value.task_type_label, 64)) ||
      (value.subscription_key !== undefined && !text(value.subscription_key, 64)) ||
      (value.notification_enabled !== undefined && typeof value.notification_enabled !== 'boolean') ||
      !(value.duration_seconds === null || (Number.isSafeInteger(value.duration_seconds) && Number(value.duration_seconds) >= 0))) return null
  // 字段白名单，避免把旧包的完整执行结果存入通知状态。
  return { schema_version: 1, event_id: value.event_id, recipient_id: value.recipient_id,
    kind: value.kind as FeedbackEvent['kind'], level: value.level as FeedbackEvent['level'],
    resource_key: value.resource_key, revision: Number(value.revision), title: value.title, summary: value.summary,
    status: value.status, task_id: value.task_id as string | null, task_type: value.task_type,
    business_id: value.business_id as string | null, business_type: value.business_type,
    duration_seconds: value.duration_seconds as number | null,
    ...(typeof value.task_name === 'string' ? { task_name: value.task_name } : {}),
    ...(typeof value.task_type_label === 'string' ? { task_type_label: value.task_type_label } : {}),
    ...(value.subscription_key === undefined ? {} : { subscription_key: value.subscription_key as string }),
    ...(value.notification_enabled === undefined ? {} : { notification_enabled: value.notification_enabled as boolean }) }
}

export function safeFeedbackText(value: unknown): string {
  const content = typeof value === 'string' ? value : ''
  return /authorization|cookie|password|passwd|token|secret|api[-_]?key|credential|traceback/i.test(content)
    ? '详细信息请在有权限的业务结果或日志页面查看' : content.replace(/[\x00-\x1f]/g, ' ').slice(0, 500)
}

export function decodeFeedback(packet: FeedbackPacket, recipientId: string, now = Date.now()): FeedbackEvent | null {
  if (!object(packet)) return null
  // 新协议错误不能降级成成功提示，未知版本等待原业务查询补偿。
  if ('feedback' in packet) return parseFeedback(packet.feedback)
  const reported = Object.values(NotificationLevelEnum).find(level => level === packet.level)
  if (packet.level != null && !reported) return null
  const data: Record<string, unknown> = object(packet.data) ? packet.data : {}
  const name = typeof data.func_name === 'string' ? data.func_name : ''
  const rawArgs = data.func_args
  const args = object(rawArgs) ? rawArgs : {}
  const finalStep = name === 'u_page_steps' && args.is_final === true
  const message = typeof packet.msg === 'string' ? packet.msg : ''
  if (!name && (packet.connection_id || /^心跳已连接！/.test(message) || message === 'pong')) return null
  const progress = ['u_page_steps', 'u_page_step_node_progress', 'u_live_workspace_status',
    't_set_actuator_config_snapshot', 't_set_actuator_config_save_result', 't_set_operation_options', 't_set_userinfo'].includes(name) && !finalStep
  const result = finalStep || ['u_test_case', 'u_test_suite_details', 'p_test_case', 'p_test_suite_details', 'executor_task_result'].includes(name)
  const configFailed = ['t_set_actuator_config_snapshot', 't_set_actuator_config_save_result'].includes(name) && args.status === false
  const key = typeof packet.message_id === 'string' && packet.message_id
    ? packet.message_id : `legacy:${name}:${packet.code}:${safeFeedbackText(packet.msg)}`
  const resultLevel = reported ? (reported === 'error' || reported === 'warning' ? 'warning' : 'info')
    : packet.code === 200 ? 'info' : 'warning'
  return { schema_version: 1, event_id: key.slice(0, 160), recipient_id: recipientId,
    kind: progress ? 'operation.progress' : result ? 'legacy.result' : 'notice',
    level: configFailed ? 'error' : result ? resultLevel : reported || (progress || packet.code === 200 ? 'info' : 'error'), resource_key: key.slice(0, 180), revision: now,
    title: configFailed ? '执行器配置未完成' : result ? '执行结果已回传' : progress ? '执行状态更新' : '消息',
    summary: configFailed ? '配置操作未成功，请在原面板查看' : result ? '请在业务页面核对服务器最终结果' : progress ? '执行进度已更新' : safeFeedbackText(packet.msg),
    status: configFailed ? 'failed' : result ? 'received' : '', task_id: null, task_type: '', business_type: '', business_id: null, duration_seconds: null }
}
