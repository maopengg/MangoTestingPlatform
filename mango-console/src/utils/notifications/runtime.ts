import useUserStore from '@/store/modules/user'
import { useNotificationMessage } from '@/store/modules/notification-message'
import { useRealtimeFeedback } from '@/store/modules/realtime-feedback'
import type { FeedbackEvent, FeedbackPacket } from '@/types/realtime-feedback'
import { createFeedbackProcessor } from './processor'
import { showFeedbackNotification, clearFeedbackNotifications } from './presenter'
import { activeFeedbackTasks, feedbackLevelPresentation, feedbackStatusText } from './levels'
import { createTransientFeedback } from './transient'

export function feedbackContext(): string {
  const user = useUserStore()
  return user.token && user.userId ? `${user.userId}:${user.roleId}:${user.token}` : ''
}
let current = ''
const transient = createTransientFeedback<FeedbackEvent>(event => { useRealtimeFeedback().recent = event })
const processor = createFeedbackProcessor({
  event: (event, keepInInbox) => {
    useRealtimeFeedback().receive(event)
    if (activeFeedbackTasks(useRealtimeFeedback().tasks).length) {
      transient.clear()
    } else if (event.notification_enabled !== false && ['task.result', 'executor.state', 'notice'].includes(event.kind)) {
      if (keepInInbox && event.level === 'error') transient.clear()
      else transient.show(event, feedbackLevelPresentation[event.level].duration)
    }
    window.dispatchEvent(new CustomEvent('mango:feedback-event', { detail: event }))
  },
  message: event => useNotificationMessage().addMessage(new Date().toLocaleString(), event.summary,
    event.level === 'error' ? 300 : 200, { eventId: event.event_id, level: event.level,
      subscriptionKey: event.subscription_key,
      kind: event.kind === 'task.result' ? 'task_result' : 'message', taskId: event.task_id ?? undefined,
      taskType: event.task_type, businessType: event.business_type, businessId: event.business_id ?? undefined,
      resultName: event.title, statusText: feedbackStatusText(event.status), errorMessage: event.level === 'error' ? event.summary : '',
      durationSeconds: event.duration_seconds, read: false }),
  toast: event => {
    const context = current, subject = `${useUserStore().userId}:${useUserStore().roleId}`
    void showFeedbackNotification(event, subject, () => current === context && feedbackContext() === context)
  },
})
export function synchronizeFeedbackIdentity() {
  const next = feedbackContext()
  if (current !== next) {
    current = next
    processor.reset(next, String(useUserStore().userId || ''))
    const realtime = useRealtimeFeedback()
    realtime.$reset()
    transient.clear()
    // 浏览器历史不能从上一个用户/角色泄露到当前身份。
    const messages = useNotificationMessage()
    const subject = next ? `${useUserStore().userId}:${useUserStore().roleId}` : ''
    realtime.subject = subject
    if (messages.subject !== subject) { messages.clearMessages(); messages.setTodoPendingCount(0) }
    messages.subject = subject
    clearFeedbackNotifications()
  }
  return next
}
export function receiveFeedback(packet: FeedbackPacket, boundContext: string) {
  synchronizeFeedbackIdentity()
  return processor.receive(packet, boundContext)
}
export function clearTemporaryFeedback() { transient.clear() }
