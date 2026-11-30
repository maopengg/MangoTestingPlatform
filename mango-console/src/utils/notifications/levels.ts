import type { FeedbackEvent, FeedbackLevel } from '@/types/realtime-feedback'

export type FeedbackTone = FeedbackLevel | 'neutral'
export const feedbackLevelPresentation: Record<FeedbackLevel, { label: string; duration: number }> = {
  info: { label: '信息', duration: 4000 },
  success: { label: '成功', duration: 4000 },
  warning: { label: '警告', duration: 8000 },
  error: { label: '错误', duration: 8000 },
}
export function feedbackToneClass(level: FeedbackTone) { return `mango-feedback-level--${level}` }
export function messageLevel(item: { level?: FeedbackLevel; status: number }): FeedbackLevel {
  return item.level && Object.prototype.hasOwnProperty.call(feedbackLevelPresentation, item.level)
    ? item.level : item.status === 1 ? 'success' : item.status === 2 ? 'info' : 'error'
}
export function feedbackStatusText(status: string) {
  return ({ success: '执行通过', failed: '执行失败', interrupted: '执行中断', timeout: '执行超时',
    cancelled: '已取消' } as Record<string, string>)[status] || '状态待确认'
}
export function activeFeedbackTasks(tasks: FeedbackEvent[]): FeedbackEvent[] {
  return tasks.filter(task => ['running', 'pending', 'waiting_executor', 'claimed'].includes(task.status))
    .sort((a, b) => Number(b.status === 'running') - Number(a.status === 'running'))
}
export interface FeedbackHeadline { level: FeedbackTone; label: string; names?: string; countLabel?: string }
export function feedbackHeadline(state: { recent: FeedbackEvent | null; tasks: FeedbackEvent[];
  connection: string; snapshotFailed: boolean; hasMore: boolean }): FeedbackHeadline {
  const tasks = activeFeedbackTasks(state.tasks)
  if (tasks.length) {
    const running = tasks.filter(task => task.status === 'running')
    const queued = tasks.length - running.length
    const shown = running.length ? running : tasks
    const names = `${running.length ? '正在执行' : '等待执行'}：${shown.slice(0, 2).map(task => task.title || '后台任务').join('、')}`
    const countLabel = `${shown.length > 2 ? '等' : '·'} ${shown.length} 项${running.length && queued ? ` · 排队 ${queued} 项` : ''}${state.hasMore ? ' · 还有更多' : ''}`
    return { level: 'info', names, countLabel, label: `${names}${countLabel}` }
  }
  const recent = state.recent
  const recentLabel = recent ? `${recent.title} · ${feedbackLevelPresentation[recent.level].label}` : ''
  if (recent) return { level: recent.level, label: recentLabel }
  return { level: 'neutral', label: '暂无活动任务' }
}
