import { isObject } from '@vueuse/core'
import { PiniaPluginContext } from 'pinia'
import { toRaw } from 'vue'

interface PresistType<S, Store> {
  enable: boolean
  option: Partial<{
    key: string
    storage: 'local' | 'session'
    include: (keyof S)[]
    exclude: (keyof S)[]
  }>
  resetToState?: ((store: Store) => void) | boolean
}

declare module 'pinia' {
  export interface DefineStoreOptionsBase<S, Store> {
    presist?: Partial<PresistType<S, Store>>
  }
}

export default ({ options, store }: PiniaPluginContext) => {
  const presist = options.presist
  if (presist && isObject(presist) && presist.enable) {
    // 设置默认值
    !presist.option && (presist.option = {})

    const key = presist.option?.key || store.$id
    presist.option!.key = key
    const storage = presist.option?.storage || 'local'
    presist.option!.storage = storage
    const storageApi = storage === 'session' ? window.sessionStorage : window.localStorage

    // 恢复状态
    if (presist.resetToState) {
      if (typeof presist.resetToState === 'boolean') {
        try {
          const json = storageApi.getItem(
            presist.option?.key
          )
          if (json) {
            store.$patch(JSON.parse(json))
          }
        } catch (error) {
          console.error(`恢复 ${store.$id} 状态失败，已清理本地缓存`, error)
          storageApi.removeItem(key)
        }
      } else if (typeof presist.resetToState === 'function') {
        presist.resetToState.call(presist, store)
      }
    }

    // 设置监听器
    store.$subscribe(
      (mutation, state) => {
        try {
          const toPersistObj = JSON.parse(JSON.stringify(toRaw(state)))
          if (presist.option?.include || presist.option?.exclude) {
            Object.keys(toPersistObj).forEach((it) => {
              if (
                (presist.option?.include && !presist.option?.include?.includes(it)) ||
                (presist.option?.exclude && presist.option?.exclude?.includes(it))
              ) {
                toPersistObj[it] = undefined
              }
            })
          }
          storageApi.setItem(key, JSON.stringify(toPersistObj))
        } catch (error) {
          console.error(`持久化 ${store.$id} 状态失败`, error)
        }
      },
      { detached: true }
    )
  }
}
