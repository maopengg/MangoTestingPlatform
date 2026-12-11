import { defineStore } from 'pinia'
import type { NotificationLevel } from '@/types/notification-level.generated'

export interface NotificationMessageItem {
  title: string
  description: string
  status: number
  code?: number
  read: boolean
  kind?: 'message' | 'task_result'
  taskId?: number | string
  taskType?: string
  businessType?: string
  businessId?: number | string
  resultName?: string
  statusText?: string
  errorMessage?: string
  durationSeconds?: number | null
  eventId?: string
  level?: NotificationLevel
  subscriptionKey?: string
}

export const useNotificationMessage = defineStore('get-notification-message', {
  state: () => {
    return {
      messageContentList: [] as NotificationMessageItem[],
      messageUnreadCount: 0,
      todoPendingCount: 0,
      subject: '',
    }
  },
  getters: {
    totalBadgeValue: (state) => state.messageUnreadCount + state.todoPendingCount,
    latestUnreadFailure: (state) => state.messageContentList.find(
      (item): item is NotificationMessageItem & { eventId: string } =>
        Boolean(item.eventId) && item.read === false && item.level === 'error'
    ),
  },
  actions: {
    setTodoPendingCount(count: number) {
      this.todoPendingCount = Math.max(0, Number(count) || 0)
    },
    addMessage(
      title: string,
      description: string,
      code: number,
      detail: Partial<NotificationMessageItem> = {}
    ) {
      if (detail.eventId && this.messageContentList.some((item: NotificationMessageItem) => item.eventId === detail.eventId)) return
      const failed = detail.level ? detail.level === 'error' : Number(code) !== 200
      const isTaskResult = detail.kind === 'task_result'
      this.messageContentList.unshift({
        title,
        description,
        code,
        read: !(failed || isTaskResult),
        ...detail,
        status: detail.level === 'info' || detail.level === 'warning' ? 2 : failed ? 0 : 1,
      })
      if (this.messageContentList.length > 200) {
        const removedItems = this.messageContentList.splice(200)
        const removedUnreadItems = removedItems.filter((item: NotificationMessageItem) => item.read === false).length
        this.messageUnreadCount = Math.max(0, this.messageUnreadCount - removedUnreadItems)
      }
      if (this.messageContentList[0].read === false) this.messageUnreadCount += 1
    },
    markAllMessagesRead() {
      this.messageUnreadCount = 0
      this.messageContentList.forEach((item: NotificationMessageItem) => {
        item.read = true
      })
    },
    markMessageRead(eventId: string) {
      const item = this.messageContentList.find((message: NotificationMessageItem) => message.eventId === eventId)
      if (item?.read === false) {
        item.read = true
        this.messageUnreadCount = Math.max(0, this.messageUnreadCount - 1)
      }
    },
    clearMessages() {
      this.messageUnreadCount = 0
      this.messageContentList.splice(0, this.messageContentList.length)
    },
  },
  presist: {
    enable: true,
    resetToState: true,
    option: {
      exclude: ['todoPendingCount'],
    },
  },
})
