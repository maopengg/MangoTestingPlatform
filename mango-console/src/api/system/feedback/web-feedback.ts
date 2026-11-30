import { get } from '@/api/http'
import type { Response } from '@/api/http'
import type { FeedbackEvent } from '@/types/realtime-feedback'

export interface ActiveFeedbackSnapshot { items: FeedbackEvent[]; has_more: boolean }

export function getActiveFeedback(silentError = false): Promise<Response<ActiveFeedbackSnapshot>> {
  return get<ActiveFeedbackSnapshot>({ url: '/system/feedback/active', silentError })
}
