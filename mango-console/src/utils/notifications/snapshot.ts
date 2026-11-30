import type { FeedbackEvent } from '@/types/realtime-feedback'

export function reconcileFeedbackSnapshot(current: FeedbackEvent[], started: Map<string, string>,
  snapshot: FeedbackEvent[], truncated: boolean) {
  const rows = new Map(snapshot.map(event => [event.resource_key, event]))
  // 查询开始后到达的 Socket 新任务或更新不能被较早的快照清掉。
  return current.filter(event => truncated || rows.has(event.resource_key) || started.get(event.resource_key) !== event.event_id)
    .map(event => {
      const row = rows.get(event.resource_key)
      // 同一执行版本的名称补齐也要更新；不能让消息去重永久保留旧占位名称。
      return row && started.get(event.resource_key) === event.event_id && row.event_id === event.event_id ? row : event
    })
}
