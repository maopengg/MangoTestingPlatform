import { App, Component, defineComponent, h } from 'vue'
import ArcoTable from '@arco-design/web-vue/es/table'
import ArcoTableColumn from '@arco-design/web-vue/es/table/table-column'
import ArcoModal from '@arco-design/web-vue/es/modal'
import ArcoDrawer from '@arco-design/web-vue/es/drawer'
import ArcoAvatar from '@arco-design/web-vue/es/avatar'
import { scaleDensityLength } from '@/hooks/app/useDisplayDensity'

interface ArcoComponentPropsOption {
  columnResizable?: { default?: boolean }
  scrollbar?: { default?: unknown }
}

export function setupArcoTableDefaults() {
  const tableProps = (ArcoTable as { props?: ArcoComponentPropsOption } | undefined)?.props
  if (tableProps?.columnResizable) {
    tableProps.columnResizable.default = true
  }
  if (tableProps?.scrollbar) {
    tableProps.scrollbar.default = () => ({ type: 'embed' })
  }
}

function scaleTableColumns(columns: unknown): unknown {
  if (!Array.isArray(columns)) return columns
  return columns.map((column) => ({
    ...column,
    width: scaleDensityLength(column.width),
    children: scaleTableColumns(column.children),
  }))
}

function scaleTableScroll(scroll: unknown) {
  if (!scroll || typeof scroll !== 'object' || Array.isArray(scroll)) return scroll
  const value = scroll as Record<string, unknown>
  return {
    ...value,
    x: scaleDensityLength(value.x),
    y: scaleDensityLength(value.y),
  }
}

const DensityTable = defineComponent({
  name: 'MangoDensityTable',
  inheritAttrs: false,
  setup(_props, { attrs, slots }) {
    return () =>
      h(
        ArcoTable as Component,
        {
          ...attrs,
          columns: scaleTableColumns(attrs.columns),
          scroll: scaleTableScroll(attrs.scroll),
        },
        slots
      )
  },
})

const DensityTableColumn = defineComponent({
  name: 'MangoDensityTableColumn',
  inheritAttrs: false,
  setup(_props, { attrs, slots }) {
    return () =>
      h(
        ArcoTableColumn as Component,
        {
          ...attrs,
          width: scaleDensityLength(attrs.width),
        },
        slots
      )
  },
})

function createDensityOverlay(name: string, component: Component) {
  return defineComponent({
    name,
    inheritAttrs: false,
    setup(_props, { attrs, slots }) {
      return () =>
        h(
          component,
          {
            ...attrs,
            width: scaleDensityLength(attrs.width),
          },
          slots
        )
    },
  })
}

const DensityModal = createDensityOverlay('MangoDensityModal', ArcoModal)
const DensityDrawer = createDensityOverlay('MangoDensityDrawer', ArcoDrawer)

const DensityAvatar = defineComponent({
  name: 'MangoDensityAvatar',
  inheritAttrs: false,
  setup(_props, { attrs, slots }) {
    return () =>
      h(
        ArcoAvatar as Component,
        {
          ...attrs,
          size: scaleDensityLength(attrs.size),
        },
        slots
      )
  },
})


export function registerDensityComponents(app: App) {
  // 精确使用模板标签名覆盖表格入口，让 JS 数字宽度与全局 rem 密度保持同一比例。
  app.component('a-table', DensityTable)
  app.component('a-table-column', DensityTableColumn)
  app.component('a-modal', DensityModal)
  app.component('a-drawer', DensityDrawer)
  app.component('a-avatar', DensityAvatar)
}
