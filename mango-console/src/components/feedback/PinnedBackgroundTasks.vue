<template>
  <Teleport to="body">
    <section
      :id="pinnedBackgroundTasksId"
      ref="panel"
      class="mango-pinned-background-tasks"
      :style="positionStyle"
      aria-label="已固定的后台任务"
      tabindex="-1"
    >
      <header class="mango-pinned-background-tasks__header">
        <button
          type="button"
          class="mango-pinned-background-tasks__handle"
          aria-label="移动后台任务窗口，聚焦后使用方向键"
          title="拖动移动，或聚焦后使用方向键"
          @pointerdown="startDrag"
          @pointermove="moveDrag"
          @pointerup="endDrag"
          @pointercancel="endDrag"
          @lostpointercapture="endDrag"
          @keydown="moveWithKeyboard"
        >
          <icon-drag-dot />
          后台任务
        </button>
        <a-button type="text" size="mini" @click="unpin">
          <template #icon><icon-pushpin /></template>
          取消固定
        </a-button>
      </header>
      <div class="mango-pinned-background-tasks__body">
        <BackgroundTaskList :tasks="tasks" :loading="feedback.snapshotLoading" />
      </div>
    </section>
  </Teleport>
</template>

<script setup lang="ts">
  import { computed, nextTick, onMounted, ref } from 'vue'
  import { useEventListener, useResizeObserver } from '@vueuse/core'
  import { scaleDensityPixels } from '@/hooks/app/useDisplayDensity'
  import { pinnedBackgroundTasksId, useBackgroundTaskPanel, type BackgroundTaskPanelPosition } from '@/store/modules/background-task-panel'
  import { useRealtimeFeedback } from '@/store/modules/realtime-feedback'
  import { activeFeedbackTasks } from '@/utils/notifications/levels'
  import BackgroundTaskList from './BackgroundTaskList.vue'

  const taskPanel = useBackgroundTaskPanel()
  const feedback = useRealtimeFeedback()
  const tasks = computed(() => feedback.subject === taskPanel.owner ? activeFeedbackTasks(feedback.tasks) : [])
  const panel = ref<HTMLElement | null>(null)
  const position = ref<BackgroundTaskPanelPosition | null>(taskPanel.position)
  let drag: { pointerId: number; offset: BackgroundTaskPanelPosition; moved: boolean } | undefined
  const positionStyle = computed(() => position.value && {
    left: `${position.value.x}px`,
    top: `${position.value.y}px`,
  })

  function setPosition(x: number, y: number) {
    const bounds = panel.value?.getBoundingClientRect()
    if (!bounds) return
    const margin = scaleDensityPixels(8)
    const { clientWidth, clientHeight } = document.documentElement
    position.value = {
      x: Math.max(margin, Math.min(x, clientWidth - bounds.width - margin)),
      y: Math.max(margin, Math.min(y, clientHeight - bounds.height - margin)),
    }
  }

  function keepInViewport() {
    const bounds = panel.value?.getBoundingClientRect()
    if (bounds) setPosition(bounds.left, bounds.top)
  }

  function startDrag(event: PointerEvent) {
    if (!event.isPrimary || event.button !== 0 || !(event.currentTarget instanceof HTMLElement)) return
    const bounds = panel.value?.getBoundingClientRect()
    if (!bounds) return
    event.currentTarget.setPointerCapture(event.pointerId)
    drag = {
      pointerId: event.pointerId,
      offset: { x: event.clientX - bounds.left, y: event.clientY - bounds.top },
      moved: false,
    }
  }

  function moveDrag(event: PointerEvent) {
    if (drag?.pointerId !== event.pointerId) return
    setPosition(event.clientX - drag.offset.x, event.clientY - drag.offset.y)
    drag.moved = true
  }

  function endDrag(event: PointerEvent) {
    if (drag?.pointerId !== event.pointerId) return
    if (drag.moved && position.value) taskPanel.rememberPosition(position.value)
    drag = undefined
  }

  const arrowDirections = new Map<string, BackgroundTaskPanelPosition>([
    ['ArrowLeft', { x: -1, y: 0 }],
    ['ArrowRight', { x: 1, y: 0 }],
    ['ArrowUp', { x: 0, y: -1 }],
    ['ArrowDown', { x: 0, y: 1 }],
  ])

  function moveWithKeyboard(event: KeyboardEvent) {
    const direction = arrowDirections.get(event.key)
    const bounds = panel.value?.getBoundingClientRect()
    if (!direction || !bounds) return
    event.preventDefault()
    const step = scaleDensityPixels(24)
    setPosition(bounds.left + direction.x * step, bounds.top + direction.y * step)
    if (position.value) taskPanel.rememberPosition(position.value)
  }

  async function unpin() {
    const trigger = document.querySelector<HTMLButtonElement>(`button[aria-controls="${pinnedBackgroundTasksId}"]`)
    taskPanel.setPinned(false)
    await nextTick()
    trigger?.focus({ preventScroll: true })
  }

  useEventListener(window, 'resize', keepInViewport)
  useResizeObserver(panel, keepInViewport)
  onMounted(keepInViewport)
</script>

<style scoped>
  .mango-pinned-background-tasks {
    position: fixed;
    z-index: 3000;
    top: 64px;
    left: 16px;
    width: 424px;
    max-width: calc(100vw - 32px);
    border-radius: 8px;
    background: var(--m-surface);
    color: var(--m-text);
    box-shadow: 0 8px 28px var(--m-overlay-mask);
  }
  .mango-pinned-background-tasks__header {
    display: flex;
    min-height: 38px;
    align-items: center;
    gap: 8px;
    padding: 0 8px 0 12px;
    border-bottom: 1px solid var(--m-border-soft);
  }
  .mango-pinned-background-tasks__handle {
    display: flex;
    flex: 1;
    align-self: stretch;
    align-items: center;
    gap: 6px;
    padding: 0;
    border: 0;
    background: transparent;
    color: inherit;
    font: inherit;
    font-weight: 600;
    text-align: left;
    cursor: grab;
    touch-action: none;
    user-select: none;
  }
  .mango-pinned-background-tasks__handle:active { cursor: grabbing; }
  .mango-pinned-background-tasks__body { padding: 0 12px 8px; }
</style>
