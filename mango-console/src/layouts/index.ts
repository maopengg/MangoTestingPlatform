import '../styles/transition.css'
import { App, Component, Plugin } from 'vue'
import { TinyEmitter } from 'tiny-emitter'

import { toHump } from '@/utils/string'
import components from '../components'

import ArcoVueIcon from '@arco-design/web-vue/es/icon'
import ArcoVue from '@arco-design/web-vue/es/arco-vue'
import ArcoTreeSelect from '@arco-design/web-vue/es/tree-select'
import { emitKey } from './injection-keys'
import { setupArcoTableDefaults, registerDensityComponents } from './adapters/density-components'

function getComponentName(key: string) {
  if (!key) {
    return ''
  }
  const paths = key.split('/')
  const name = paths
    .filter((it) => !!it && it !== '.')
    .reverse()
    .find(
      (it) =>
        it !== 'index.vue' &&
        it !== 'index.ts' &&
        it !== 'index.js' &&
        it !== 'index.jsx' &&
        it !== 'index.tsx'
    )
    ?.replace('.vue', '')
    ?.replace('.tsx', '')
  return name || ''
}

export function registerComponents(app: App) {
  const components = import.meta.glob('./**/**.{vue,tsx}', { eager: true })
  Object.keys({ ...components }).forEach((it: string) => {
    const moduleComponent = components[it] as { default?: { name?: string } } | undefined
    app.component(
      moduleComponent?.default?.name || toHump(getComponentName(it)),
      moduleComponent?.default as Component
    )
  })
}



function install(app: App) {
  setupArcoTableDefaults()
  // 预构建循环依赖可能让批量 install 捕获未初始化的 TreeSelect；从已就绪的公开导出注册。
  const arcoPlugins = new Set(
    Object.values(ArcoVue).filter(
      (component) =>
        component &&
        typeof component === 'object' &&
        'install' in component &&
        typeof component.install === 'function'
    )
  )
  for (const plugin of arcoPlugins) app.use(plugin as Plugin)
  app.use(ArcoVueIcon)
  app.use(ArcoTreeSelect)
  registerDensityComponents(app)
  registerComponents(app)
  app.use(components, { getComponentName })
  app.provide(emitKey, new TinyEmitter())
}

export function setupGlobalComponent(app: App) {
  install(app)
}
