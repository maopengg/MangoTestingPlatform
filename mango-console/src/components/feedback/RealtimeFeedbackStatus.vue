<template>
  <div class="mango-realtime-status">
    <a-popover v-if="tasks.length || state.recent" trigger="click" position="bottom">
      <a-button type="text" size="small" class="mango-realtime-status__trigger" :class="feedbackToneClass(headline.level)" :title="headline.label" :aria-label="`${headline.label}，查看详情`">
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
          </div>
          <MangoPanelSpin v-if="tasks.length" :loading="state.snapshotLoading" class="mango-realtime-status__body">
            <ul class="mango-realtime-status__list mango-native-scrollbar">
              <li v-for="task in tasks" :key="task.resource_key">
                <span class="mango-realtime-status__task-title" :title="task.title">{{ task.title }}</span><span class="mango-realtime-status__state">{{ statusLabel(task.status) }}</span>
              </li>
            </ul>
          </MangoPanelSpin>
          <p v-if="!tasks.length && state.recent" class="mango-realtime-status__recent" data-feedback-kind="execution-result">{{ state.recent.title }} · {{ state.recent.summary }}</p>
        </section>
      </template>
    </a-popover>
  </div>
</template>
<script setup lang="ts">
import { computed } from 'vue'
import { IconSync, IconInfoCircle, IconCheckCircle, IconExclamationCircle, IconCloseCircle } from '@arco-design/web-vue/es/icon'
import { useRealtimeFeedback } from '@/hooks/feedback/useRealtimeFeedback'
import { activeFeedbackTasks, feedbackHeadline, feedbackToneClass } from '@/utils/notifications/levels'
import MangoPanelSpin from '@/components/feedback/MangoPanelSpin.vue'

const { state } = useRealtimeFeedback()
const tasks = computed(() => activeFeedbackTasks(state.tasks))
const headline = computed(() => feedbackHeadline(state))
function statusLabel(status: string) {
  return ({ pending: '排队中', waiting_executor: '等待执行器', claimed: '已领取', running: '执行中' } as Record<string, string>)[status] || '状态同步中'
}
</script>
<style scoped>
.mango-realtime-status { flex: 1; min-width: 0; display: flex; justify-content: flex-start; padding: 0 var(--m-page-gap); }
.mango-realtime-status__trigger { display: inline-flex; min-width: 0; max-width: 100%; gap: var(--m-space-xs); color: var(--m-feedback-ink); background: var(--m-feedback-bg); border-radius: var(--m-radius-lg); }
.mango-realtime-status__trigger:hover,
.mango-realtime-status__trigger:active { color: var(--m-feedback-ink); background: var(--m-feedback-hover-bg); }
.mango-realtime-status__label { display: block; min-width: 0; max-width: 240px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.mango-realtime-status__count { flex-shrink: 0; white-space: nowrap; }
.mango-realtime-status__panel { width: 400px; max-width: calc(100vw - 64px); min-width: 0; color: var(--m-text); font-size: var(--m-font-body); }
.mango-realtime-status__heading { display: flex; align-items: center; justify-content: space-between; gap: var(--m-page-gap); }
.mango-realtime-status__body { display: block; width: 100%; min-height: 64px; }
.mango-realtime-status__list { list-style: none; padding: 0; margin: 0; max-height: 240px; overflow: auto; }
.mango-realtime-status__list li { display: flex; justify-content: space-between; align-items: center; gap: var(--m-page-gap); padding: var(--m-page-gap) 0; border-bottom: 1px solid var(--m-border-soft); }
.mango-realtime-status__state { color: var(--m-muted); white-space: nowrap; }
.mango-realtime-status__task-title { flex: 1; min-width: 0; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.mango-realtime-status__recent { overflow-wrap: anywhere; color: var(--m-text-2); margin: var(--m-page-gap) 0 0; }
@media (max-width: 1400px) { .mango-realtime-status__label { max-width: 140px; } }
</style>
