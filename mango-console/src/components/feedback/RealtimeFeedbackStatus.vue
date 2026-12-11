<template>
  <div class="mango-realtime-status">
    <a-popover v-if="failure" trigger="click" position="bottom">
      <a-button
        type="text"
        size="small"
        class="mango-realtime-status__trigger mango-feedback-level--error"
        :title="failureLabel"
        :aria-label="`${failureLabel}，查看失败详情`"
      >
        <template #icon><IconCloseCircle /></template>
        <span class="mango-realtime-status__label">{{ failureLabel }}</span>
      </a-button>
      <template #content>
        <section class="mango-realtime-status__panel" aria-label="未确认的失败">
          <div class="mango-realtime-status__heading">
            <strong>{{ failureLabel }}</strong>
          </div>
          <p class="mango-realtime-status__recent" data-feedback-kind="execution-result">
            {{ failure.description }}
          </p>
          <a-button size="small" @click="notifications.markMessageRead(failure.eventId)">已知晓</a-button>
        </section>
      </template>
    </a-popover>
    <a-popover
      v-if="tasks.length || state.recent"
      :popup-visible="tasksPopupVisible && !taskPanel.isPinned"
      trigger="click"
      position="bottom"
      @popup-visible-change="onTasksPopupVisibleChange"
    >
      <a-button
        type="text"
        size="small"
        class="mango-realtime-status__trigger"
        :class="feedbackToneClass(headline.level)"
        :title="headline.label"
        :aria-label="`${headline.label}，查看详情`"
        :aria-expanded="tasksPopupVisible || taskPanel.isPinned"
        :aria-controls="taskPanel.isPinned ? pinnedBackgroundTasksId : undefined"
        @click="focusPinnedTasks"
      >
        <template #icon>
          <IconCheckCircle v-if="headline.level === 'success'" />
          <IconExclamationCircle v-else-if="headline.level === 'warning'" />
          <IconCloseCircle v-else-if="headline.level === 'error'" />
          <IconSync v-else-if="tasks.length" />
          <IconInfoCircle v-else />
        </template>
        <span v-if="headline.names" class="mango-realtime-status__label">{{ headline.names }}</span>
        <span v-if="headline.countLabel" class="mango-realtime-status__count">{{ headline.countLabel }}</span>
        <span v-if="!headline.names" class="mango-realtime-status__label">{{ headline.label }}</span>
      </a-button>
      <template #content>
        <section class="mango-realtime-status__panel" aria-label="后台任务">
          <div class="mango-realtime-status__heading">
            <strong>{{ tasks.length ? '后台任务' : '最新反馈' }}</strong>
            <a-button v-if="tasks.length" type="text" size="mini" @click="pinTasks">
              <template #icon><icon-pushpin /></template>
              固定
            </a-button>
          </div>
          <BackgroundTaskList v-if="tasks.length" :tasks="tasks" :loading="state.snapshotLoading" />
          <p v-if="!tasks.length && state.recent" class="mango-realtime-status__recent" data-feedback-kind="execution-result">{{ state.recent.title }} · {{ state.recent.summary }}</p>
        </section>
      </template>
    </a-popover>
  </div>
</template>
<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { IconSync, IconInfoCircle, IconCheckCircle, IconExclamationCircle, IconCloseCircle } from '@arco-design/web-vue/es/icon'
import { useRealtimeFeedback } from '@/hooks/feedback/useRealtimeFeedback'
import { activeFeedbackTasks, feedbackHeadline, feedbackToneClass } from '@/utils/notifications/levels'
import BackgroundTaskList from './BackgroundTaskList.vue'
import { pinnedBackgroundTasksId, useBackgroundTaskPanel } from '@/store/modules/background-task-panel'
import { useNotificationMessage } from '@/store/modules/notification-message'

const { state } = useRealtimeFeedback()
const taskPanel = useBackgroundTaskPanel()
const tasksPopupVisible = ref(false)
const notifications = useNotificationMessage()
const failure = computed(() => notifications.latestUnreadFailure)
const failureLabel = computed(() => {
  const item = failure.value
  if (!item) return ''
  const status = item.kind === 'task_result' ? item.statusText || '执行失败' : '失败'
  return `${status} · ${item.resultName || item.title}`
})
const tasks = computed(() => activeFeedbackTasks(state.tasks))
const headline = computed(() => feedbackHeadline(state))
watch(() => Boolean(tasks.value.length || state.recent), available => {
  if (!available) tasksPopupVisible.value = false
})

function onTasksPopupVisibleChange(visible: boolean) {
  if (!taskPanel.isPinned) tasksPopupVisible.value = visible
}

function focusPinnedTasks() {
  if (taskPanel.isPinned) document.getElementById(pinnedBackgroundTasksId)?.focus({ preventScroll: true })
}

async function pinTasks() {
  tasksPopupVisible.value = false
  taskPanel.setPinned(true)
  await nextTick()
  focusPinnedTasks()
}
</script>
<style scoped>
.mango-realtime-status { flex: 1; min-width: 0; display: flex; justify-content: flex-start; align-items: center; gap: var(--m-space-xs); padding: 0 var(--m-page-gap); }
.mango-realtime-status__trigger { display: inline-flex; min-width: 0; max-width: 100%; gap: var(--m-space-xs); color: var(--m-feedback-ink); background: var(--m-feedback-bg); border-radius: var(--m-radius-lg); }
.mango-realtime-status__trigger:hover,
.mango-realtime-status__trigger:active { color: var(--m-feedback-ink); background: var(--m-feedback-hover-bg); }
.mango-realtime-status__label { display: block; min-width: 0; max-width: 240px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.mango-realtime-status__count { flex-shrink: 0; white-space: nowrap; }
.mango-realtime-status__panel { width: 400px; max-width: calc(100vw - 64px); min-width: 0; color: var(--m-text); font-size: var(--m-font-body); }
.mango-realtime-status__heading { display: flex; align-items: center; justify-content: space-between; gap: var(--m-page-gap); }
.mango-realtime-status__recent { overflow-wrap: anywhere; color: var(--m-text-2); margin: var(--m-page-gap) 0 0; }
@media (max-width: 1400px) { .mango-realtime-status__label { max-width: 140px; } }
</style>
