<template>
  <div class="mango-message-content">
    <div class="mango-message-content__toolbar">
      <div class="mango-message-content__filter">
        <a-select
          v-model="activeFilter"
          size="small"
          aria-label="按通知类型筛选"
          :loading="loadingCategories"
          :options="filterOptions"
        />
      </div>
      <a-button v-if="categoriesFailed" type="text" size="mini" @click="catalogRequest++">
        重试加载分类
      </a-button>
      <a-space size="mini">
        <a-button
          type="outline"
          size="mini"
          :disabled="notificationMessage.messageUnreadCount === 0"
          @click="notificationMessage.markAllMessagesRead()"
          data-testid="qa-components-feedback-messagecontent-button-全部已读"
          >全部已读</a-button
        >
        <a-button
          type="outline"
          size="mini"
          @click="clearMsg"
          data-testid="qa-components-feedback-messagecontent-button-清空消息"
          >清空消息</a-button
        >
      </a-space>
    </div>

    <div class="mango-message-content-list mango-custom-scrollbar">
      <a-list :bordered="false" :scrollbar="false" class="mango-message-list" size="small">
        <a-list-item
          v-for="(item, index) of filteredMessages"
          :key="index"
          :class="[feedbackToneClass(messageLevel(item)), {
            'is-unread': item.read === false,
          }]"
        >
          <a-list-item-meta>
            <template #avatar>
              <a-avatar class="mango-message-content-avatar mango-message-content-avatar--level" :aria-label="feedbackLevelPresentation[messageLevel(item)].label">
                <icon-check v-if="messageLevel(item) === 'success'" />
                <icon-exclamation-circle v-else-if="messageLevel(item) === 'warning'" />
                <icon-close v-else-if="messageLevel(item) === 'error'" />
                <icon-info-circle v-else />
              </a-avatar>
            </template>
            <template #title>
              <div v-if="item.kind === 'task_result'" class="mango-message-result__title">
                <span>{{ item.resultName || '测试任务' }}</span>
                <span
                  class="mango-message-result__status"
                >
                  {{ item.statusText || feedbackLevelPresentation[messageLevel(item)].label }}
                </span>
              </div>
              <span v-else>{{ item.resultName || item.title }}</span>
            </template>
            <template #description>
              <div v-if="item.kind === 'task_result'" class="mango-message-result">
                <div data-feedback-kind="execution-result" v-if="messageLevel(item) === 'error'" class="mango-message-result__reason">
                  失败原因：{{ item.errorMessage || '未返回具体原因，请进入结果详情查看' }}
                </div>
                <div v-else-if="messageLevel(item) === 'success'" class="mango-message-result__summary">
                  测试执行完成，结果符合预期。
                </div>
                <div v-else class="mango-message-result__summary">{{ item.description }}</div>
                <div class="mango-message-result__meta">
                  <span>{{ item.title }}</span>
                  <span v-if="item.durationSeconds !== null && item.durationSeconds !== undefined">
                    耗时 {{ formatDuration(item.durationSeconds) }}
                  </span>
                  <span v-if="item.taskId">任务 #{{ item.taskId }}</span>
                </div>
                <a-button
                  v-if="canViewResult(item)"
                  type="text"
                  size="mini"
                  class="mango-message-result__action"
                  @click="viewResult(item)"
                >
                  查看用例
                </a-button>
              </div>
              <span v-else>{{ item.description }}</span>
            </template>
          </a-list-item-meta>
        </a-list-item>
        <div v-if="filteredMessages.length === 0" class="mango-message-content-list__empty">
          {{ activeFilter === 'all' ? '暂无消息' : '暂无此类消息' }}
        </div>
      </a-list>
    </div>
  </div>
</template>

<script lang="ts" setup>
  import { computed, ref, watch } from 'vue'
  import { useRouter } from 'vue-router'
  import { getNotificationSubscriptions, type NotificationSubscription } from '@/api/user/notification-subscriptions'
  import useUserStore from '@/store/modules/user'
  import { feedbackLevelPresentation, feedbackToneClass, messageLevel } from '@/utils/notifications/levels'
  import { readNotificationSubscriptions } from '@/utils/notifications/subscriptions'
  import { reportLoadError, runLoadRequest } from '@/utils/request/load-error'
  import {
    type NotificationMessageItem,
    useNotificationMessage,
  } from '@/store/modules/notification-message'

  const notificationMessage = useNotificationMessage()
  const user = useUserStore()
  const router = useRouter()
  const activeFilter = ref('all')
  const categories = ref<NotificationSubscription[]>([])
  const loadingCategories = ref(false)
  const categoriesFailed = ref(false)
  const catalogRequest = ref(0)

  watch(
    () => [user.token, user.userId, user.roleId, user.selected_environment, catalogRequest.value],
    async (_, __, onCleanup) => {
      let current = true
      onCleanup(() => { current = false })
      const token = user.token
      activeFilter.value = 'all'
      categories.value = []
      categoriesFailed.value = false
      loadingCategories.value = Boolean(token)
      if (!token) return

      try {
        const response = await runLoadRequest(true, () => getNotificationSubscriptions(token))
        if (current) categories.value = readNotificationSubscriptions(response)
      } catch (error) {
        if (current) {
          categoriesFailed.value = true
          reportLoadError(error, '通知分类加载失败，请重试')
        }
      } finally {
        if (current) loadingCategories.value = false
      }
    },
    { immediate: true, flush: 'sync' }
  )

  const filterOptions = computed(() => [
    { value: 'all', label: '全部消息' },
    ...categories.value.map(({ key, name }) => ({ value: key, label: name })),
  ])
  const filteredMessages = computed(() => {
    return activeFilter.value === 'all'
      ? notificationMessage.messageContentList
      : notificationMessage.messageContentList.filter((item) =>
        (item.subscriptionKey || (item.kind === 'task_result' ? 'task_result' : undefined)) === activeFilter.value
      )
  })

  function clearMsg() {
    notificationMessage.clearMessages()
  }

  function formatDuration(value: number | null | undefined) {
    const total = Math.max(0, Number(value) || 0)
    const minutes = Math.floor(total / 60)
    const seconds = total % 60
    return minutes > 0 ? `${minutes}分${seconds}秒` : `${seconds}秒`
  }

  function canViewResult(item: NotificationMessageItem) {
    return Boolean(
      item.businessId && ['ui_case', 'ui_case_step'].includes(String(item.taskType || ''))
    )
  }

  function viewResult(item: NotificationMessageItem) {
    if (!canViewResult(item)) return
    router.push({
      path: '/uitest/case/details',
      query: { id: String(item.businessId) },
    })
  }
</script>

<style scoped>
  .mango-message-content {
    display: flex;
    width: 100%;
    height: 100%;
    min-height: 0;
    flex-direction: column;
    color: var(--m-text);
    background: var(--m-surface);
  }

  .mango-message-content__toolbar {
    display: flex;
    flex: none;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 6px 12px;
    border-bottom: 1px solid var(--m-border);
  }

  .mango-message-content__filter {
    width: 200px;
    max-width: 100%;
  }

  .mango-message-content-list {
    min-height: 0;
    flex: 1;
    overflow-x: hidden;
    overflow-y: auto;
    overscroll-behavior: contain;
    scrollbar-gutter: stable;
  }

  .mango-message-list :deep(.arco-list-spin) {
    height: auto;
    overflow: visible;
  }

  :deep(.arco-list-item) {
    border-bottom-color: var(--m-border-soft);
    transition: background-color 0.16s ease;
  }

  :deep(.arco-list-item:hover) {
    background: var(--m-table-row-hover);
  }

  :deep(.arco-list-item.is-unread) {
    box-shadow: inset 1px 0 0 var(--m-feedback-accent);
  }

  :deep(.arco-list-item-meta-title) {
    color: var(--m-text);
  }

  :deep(.arco-list-item-meta-description) {
    color: var(--m-muted);
  }

  .mango-message-content-avatar {
    color: var(--m-on-primary);
  }

  .mango-message-content-avatar--level {
    color: var(--m-feedback-ink);
    background: var(--m-feedback-bg);
  }

  .mango-message-result__title {
    display: flex;
    min-width: 0;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }

  .mango-message-result__title > span:first-child {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .mango-message-result__status {
    flex: none;
    font-size: 12px;
    font-weight: 600;
    color: var(--m-feedback-ink);
  }

  .mango-message-result__reason {
    color: var(--m-danger);
  }

  .mango-message-result__reason,
  .mango-message-result__summary {
    margin-bottom: 4px;
    line-height: 1.55;
  }

  .mango-message-result__meta {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 10px;
    color: var(--m-muted);
    font-size: 12px;
  }

  .mango-message-result__action {
    height: 24px;
    margin-top: 4px;
    padding: 0;
  }

  .mango-message-content-list__empty {
    display: flex;
    min-height: 280px;
    align-items: center;
    justify-content: center;
    color: var(--m-muted);
  }

  .mango-custom-scrollbar::-webkit-scrollbar {
    width: 8px;
    height: 8px;
  }
  .mango-custom-scrollbar::-webkit-scrollbar-thumb {
    background: var(--m-scrollbar-thumb);
    border-radius: 4px;
  }
</style>
