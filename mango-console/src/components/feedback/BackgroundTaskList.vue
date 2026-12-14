<template>
  <MangoPanelSpin :loading="loading" class="mango-background-task-list">
    <ul v-if="tasks.length" class="mango-background-task-list__items mango-native-scrollbar">
      <li v-for="task in tasks" :key="task.resource_key">
        <div class="mango-background-task-list__names">
          <span
            class="mango-background-task-list__title"
            :class="{ 'mango-background-task-list__title--cleanup': task.task_type === 'data_factory_cleanup' }"
            :title="backgroundTaskTitle(task, true)"
          >{{ backgroundTaskTitle(task, true) }}</span>
          <span v-if="task.task_name" class="mango-background-task-list__detail" :title="task.task_name">
            任务 · {{ task.task_name }}
          </span>
          <span v-else-if="task.task_type_label && task.task_type_label !== task.title"
            class="mango-background-task-list__detail" :title="task.task_type_label">
            任务类型 · {{ task.task_type_label }}
          </span>
        </div>
        <span class="mango-background-task-list__status">{{ statusLabel(task.status) }}</span>
      </li>
    </ul>
    <div v-else class="mango-empty-state">{{ loading ? '正在同步后台任务' : '暂无后台任务' }}</div>
  </MangoPanelSpin>
</template>

<script setup lang="ts">
  import MangoPanelSpin from './MangoPanelSpin.vue'
  import type { FeedbackEvent } from '@/types/realtime-feedback'
  import { backgroundTaskTitle } from '@/utils/notifications/levels'

  defineProps<{ tasks: FeedbackEvent[]; loading: boolean }>()

  const statusLabels: Record<string, string> = {
    pending: '排队中',
    waiting_executor: '等待执行器',
    claimed: '已领取',
    running: '执行中',
  }

  function statusLabel(status: string) {
    return statusLabels[status] || '状态同步中'
  }
</script>

<style scoped>
  .mango-background-task-list { display: block; width: 100%; min-width: 0; }
  .mango-background-task-list__items {
    list-style: none;
    padding: 0;
    margin: 0;
    max-height: min(240px, max(0px, calc(100dvh - 84px)));
    overflow: auto;
    overscroll-behavior: contain;
  }
  .mango-background-task-list__items li {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: var(--m-page-gap);
    padding: var(--m-page-gap) 0;
    border-bottom: 1px solid var(--m-border-soft);
  }
  .mango-background-task-list__status { color: var(--m-muted); white-space: nowrap; }
  .mango-background-task-list__names {
    flex: 1;
    min-width: 0;
  }
  .mango-background-task-list__title,
  .mango-background-task-list__detail {
    display: block;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .mango-background-task-list__detail {
    margin-top: 3px;
    color: var(--m-muted);
    font-size: var(--m-font-caption);
  }
  .mango-background-task-list__title--cleanup {
    white-space: normal;
    overflow-wrap: anywhere;
  }
</style>
