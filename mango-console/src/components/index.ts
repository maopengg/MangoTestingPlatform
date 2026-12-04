import { App } from 'vue'
import { toHump } from '@/utils/string'

export default {
  install(app: App, options: { getComponentName: (path: string) => string }) {
    const { getComponentName } = options
    const components = import.meta.glob(
      ['./**/*.{vue,tsx}', '!./table/FunctionalCaseGrid.vue'],
      { eager: true }
    )
    Object.keys(components).forEach((it: string) => {
      const component = components[it] as { default?: { name?: string } }
      app.component(
        component.default?.name || toHump(getComponentName(it)),
        component.default
      )
    })
  },
}
