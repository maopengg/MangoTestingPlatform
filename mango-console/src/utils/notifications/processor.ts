import type { FeedbackEvent, FeedbackPacket } from '@/types/realtime-feedback'
import { decodeFeedback } from './protocol'

interface FeedbackSink {
  event: (event: FeedbackEvent) => void
  message: (event: FeedbackEvent) => void
  toast: (event: FeedbackEvent) => void
}

export function createFeedbackProcessor(sink: FeedbackSink) {
  let context = '', recipient = ''
  const seen = new Map<string, number>(), versions = new Map<string, { revision: number; terminal: boolean }>()
  function reset(nextContext: string, nextRecipient: string) {
    context = nextContext; recipient = nextRecipient; seen.clear(); versions.clear()
  }
  function receive(packet: FeedbackPacket, boundContext: string) {
    if (!context || context !== boundContext || !recipient) return false
    const event = decodeFeedback(packet, recipient)
    if (!event || event.recipient_id !== recipient) return false
    const previous = versions.get(event.resource_key)
    if (previous && (previous.revision > event.revision || (previous.terminal && event.kind === 'task.progress'))) return false
    const timestamp = Date.now()
    for (const [key, at] of seen) if (timestamp - at > 30 * 60_000) seen.delete(key)
    if (seen.has(event.event_id)) return false
    seen.set(event.event_id, timestamp)
    if (seen.size > 500) seen.delete(seen.keys().next().value!)
    versions.set(event.resource_key, { revision: event.revision, terminal: event.kind === 'task.result' })
    if (versions.size > 200) versions.delete(versions.keys().next().value!)
    sink.event(event)
    if (event.notification_enabled !== false && ['task.result', 'legacy.result', 'notice'].includes(event.kind)) {
      sink.message(event)
      sink.toast(event)
    }
    return true
  }
  return { reset, receive }
}
