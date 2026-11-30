import { Notification } from '@arco-design/web-vue'
import type { FeedbackEvent } from '@/types/realtime-feedback'
import { claimFeedbackToast } from './toast-coordination'
import { feedbackLevelPresentation } from './levels'

const open = new Set<string>()
export async function showFeedbackNotification(event: FeedbackEvent, scope: string, isCurrent: () => boolean) {
  if (typeof document !== 'undefined' && document.visibilityState !== 'visible') return
  if (globalThis.crypto?.subtle) {
    try {
      const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(event.event_id))
      const digest = Array.from(new Uint8Array(bytes)).map(value => value.toString(16).padStart(2, '0')).join('')
      const claim = () => isCurrent() && document.visibilityState === 'visible' &&
        claimFeedbackToast(localStorage, scope, digest)
      const locks = (navigator as Navigator & { locks?: { request: (name: string, callback: () => boolean) => Promise<boolean> } }).locks
      const accepted = locks ? await locks.request(`mango:feedback-toast:${scope}`, claim) : claim()
      if (!accepted) return
    } catch { /* 跨标签协调不可用时仍保留单标签去重。 */ }
  }
  if (!isCurrent() || document.visibilityState !== 'visible') return
  if (open.size >= 3 || open.has(event.event_id)) return
  open.add(event.event_id)
  Notification[event.level]({ id: event.event_id, title: event.title, content: event.summary,
    position: 'topRight', duration: feedbackLevelPresentation[event.level].duration,
    closable: true, onClose: () => open.delete(event.event_id) })
}
export function clearFeedbackNotifications() {
  for (const id of open) Notification.remove(id)
  open.clear()
}
