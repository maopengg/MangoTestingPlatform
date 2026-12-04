import {
  defineComponent,
  h,
  computed,
  ref,
  getCurrentInstance,
  onUnmounted,
  inject,
  Ref,
} from 'vue'
import { on, off } from './util'

import { renderThumbStyle, BAR_MAP } from './util'

function readNumericProperty(source: unknown, key: string): number {
  const value = (source as Record<string, unknown>)[key]
  return typeof value === 'number' ? value : Number(value)
}

export default defineComponent({
  name: 'Bar',

  props: {
    vertical: Boolean,
    size: String,
    move: Number,
  },

  setup(props) {
    const instance = getCurrentInstance()
    const thumb = ref()
    // Scrollbar wrap exposes dynamic scroll metrics (scrollTop/scrollLeft/scrollHeight/scrollWidth).
    const wrap = inject<Ref<HTMLElement & Record<string, number>>>(
      'scroll-bar-wrap',
      {} as Ref<HTMLElement & Record<string, number>>
    )
    const bar = computed(() => {
      return BAR_MAP[props.vertical ? 'vertical' : 'horizontal']
    })
    const barStore = ref<Record<string, number>>({})
    const cursorDown = ref()
    const clickThumbHandler = (e: MouseEvent) => {
      // prevent click event of right button
      if (e.ctrlKey || e.button === 2) {
        return
      }
      window.getSelection()?.removeAllRanges()
      startDrag(e)
      const thumbTarget = e.currentTarget as HTMLElement
      barStore.value[bar.value.axis] =
        readNumericProperty(thumbTarget, bar.value.offset) -
        (readNumericProperty(e, bar.value.client) -
          readNumericProperty(thumbTarget.getBoundingClientRect(), bar.value.direction))
    }

    const clickTrackHandler = (e: MouseEvent) => {
      const trackTarget = e.target as HTMLElement
      const offset = Math.abs(
        readNumericProperty(trackTarget.getBoundingClientRect(), bar.value.direction) -
          readNumericProperty(e, bar.value.client)
      )
      const thumbHalf = thumb.value[bar.value.offset] / 2
      const thumbPositionPercentage =
        ((offset - thumbHalf) * 100) / readNumericProperty(instance?.vnode.el, bar.value.offset)

      wrap.value[bar.value.scroll] =
        (thumbPositionPercentage * wrap.value[bar.value.scrollSize]) / 100
    }
    const startDrag = (e: MouseEvent) => {
      e.stopImmediatePropagation()
      cursorDown.value = true
      on(document, 'mousemove', mouseMoveDocumentHandler)
      on(document, 'mouseup', mouseUpDocumentHandler)
      document.onselectstart = () => false
    }

    const mouseMoveDocumentHandler = (e: MouseEvent) => {
      if (cursorDown.value === false) return
      const prevPage = barStore.value[bar.value.axis]

      if (!prevPage) return

      const offset =
        (readNumericProperty(instance?.vnode.el, bar.value.direction) -
          readNumericProperty(e, bar.value.client)) * -1
      const thumbClickPosition = thumb.value[bar.value.offset] - prevPage
      const thumbPositionPercentage =
        ((offset - thumbClickPosition) * 100) / readNumericProperty(instance?.vnode.el, bar.value.offset)
      wrap.value[bar.value.scroll] =
        (thumbPositionPercentage * wrap.value[bar.value.scrollSize]) / 100
    }

    function mouseUpDocumentHandler() {
      cursorDown.value = false
      barStore.value[bar.value.axis] = 0
      off(document, 'mousemove', mouseMoveDocumentHandler)
      document.onselectstart = null
    }

    onUnmounted(() => {
      off(document, 'mouseup', mouseUpDocumentHandler)
    })

    return () =>
      h(
        'div',
        {
          class: ['mango-scrollbar__bar', 'mango-is-' + bar.value.key],
          onMousedown: clickTrackHandler,
        },
        h('div', {
          ref: thumb,
          class: 'mango-scrollbar__thumb',
          onMousedown: clickThumbHandler,
          style: renderThumbStyle({
            size: props.size,
            move: props.move,
            bar: bar.value,
          }),
        })
      )
  },
})
