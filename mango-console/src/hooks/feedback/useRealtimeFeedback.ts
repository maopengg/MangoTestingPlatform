import { onBeforeUnmount, onMounted, watch } from 'vue'
import useUserStore from '@/store/modules/user'
import { useRealtimeFeedback as useRealtimeFeedbackStore } from '@/store/modules/realtime-feedback'
import { getActiveFeedback } from '@/api/system/feedback/web-feedback'
import { clearTemporaryFeedback, feedbackContext, receiveFeedback, synchronizeFeedbackIdentity } from '@/utils/notifications/runtime'
import { parseFeedback } from '@/utils/notifications/protocol'
import { reconcileFeedbackSnapshot } from '@/utils/notifications/snapshot'
import { websocketService } from '@/utils/connection/websocket'
import { runLoadRequest, reportLoadError } from '@/utils/request/load-error'

export function useRealtimeFeedback() {
  const user = useUserStore(), state = useRealtimeFeedbackStore()
  let requestVersion = 0, disposed = false
  let pendingContext = ''
  let timer: ReturnType<typeof setInterval> | undefined
  async function refresh(quiet = true) {
    const context = feedbackContext(), version = ++requestVersion
    if (!context) return
    pendingContext = context
    const startedTasks = new Map(state.tasks.map(event => [event.resource_key, event.event_id]))
    const current = () => !disposed && version === requestVersion && context === feedbackContext()
    if (!quiet) state.snapshotLoading = true
    try {
      const response = await runLoadRequest(quiet, () => getActiveFeedback(quiet))
      if (!current()) return
      const data = response.data
      if (!Array.isArray(data?.items) || data.items.length > 100 || typeof data.has_more !== 'boolean') throw new Error('Invalid feedback snapshot')
      const events = data.items.map(parseFeedback)
      if (events.some(event => !event || event.kind !== 'task.progress' || event.recipient_id !== String(user.userId))) throw new Error('Invalid feedback owner')
      for (const feedback of events) receiveFeedback({ feedback }, context)
      state.tasks = reconcileFeedbackSnapshot(state.tasks, startedTasks,
        events.filter((event): event is NonNullable<typeof event> => event !== null), data.has_more)
      state.hasMore = data.has_more
      state.snapshotFailed = false
    } catch (error) {
      if (current()) {
        state.snapshotFailed = true
        if (!quiet) reportLoadError(error, '任务状态加载失败，请重试', false)
      }
    } finally {
      if (current()) { state.snapshotLoading = false; pendingContext = '' }
    }
  }
  // 保留查询补偿，不因新增通知改变原页面的执行轮询。
  function opened() { void refresh(true) }
  watch(() => [user.userId, user.roleId, user.token].join(':'), (_, previous) => {
    requestVersion++; state.snapshotLoading = false
    synchronizeFeedbackIdentity()
    if (previous && user.token && websocketService.isConnected()) {
      websocketService.disconnect()
      websocketService.connect(user.userName, user.password)
    }
    if (user.token) void refresh(false)
  }, { immediate: true })
  onMounted(() => {
    window.addEventListener('mango:websocket-open', opened)
    // 全局布局不绑定某个路由，不能使用离开初始路由就暂停的页面轮询。
    timer = setInterval(() => {
      if (document.visibilityState === 'visible' && user.token && pendingContext !== feedbackContext()) void refresh(true)
    }, 5000)
  })
  onBeforeUnmount(() => { disposed = true; requestVersion++; clearInterval(timer); clearTemporaryFeedback(); window.removeEventListener('mango:websocket-open', opened) })
  return { state, refresh: () => refresh(false) }
}
