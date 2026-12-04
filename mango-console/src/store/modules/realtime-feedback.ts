import { defineStore } from 'pinia'
import type { FeedbackEvent } from '@/types/realtime-feedback'
import { activeFeedbackTasks } from '@/utils/notifications/levels'

export const useRealtimeFeedback = defineStore('realtime-feedback', {
  state: () => ({ connection: 'disconnected', tasks: [] as FeedbackEvent[], recent: null as FeedbackEvent | null,
    hasMore: false, snapshotLoading: false, snapshotFailed: false, subject: '' }),
  actions: {
    receive(event: FeedbackEvent) {
      if (event.kind === 'task.progress') {
        const index = this.tasks.findIndex((row: FeedbackEvent) => row.resource_key === event.resource_key)
        if (index < 0) this.tasks.unshift(event)
        else if (this.tasks[index].revision <= event.revision) this.tasks[index] = event
        this.tasks = this.tasks.slice(0, 100)
      } else if (event.kind === 'task.result') {
        this.tasks = this.tasks.filter((row: FeedbackEvent) => row.resource_key !== event.resource_key)
        if (event.notification_enabled !== false && !activeFeedbackTasks(this.tasks).length) this.recent = event
      } else if (['executor.state', 'notice', 'legacy.result'].includes(event.kind)) {
        if (event.notification_enabled !== false && !activeFeedbackTasks(this.tasks).length) this.recent = event
      }
      if (activeFeedbackTasks(this.tasks).length) this.recent = null
    },
  },
})
