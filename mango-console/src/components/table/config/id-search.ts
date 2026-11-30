import { Message } from '@arco-design/web-vue'
import { customRef, type Ref } from 'vue'
import { normalizeIdSearchValue } from '@/utils/search/id-search'

export function createIdSearchValue(initialValue = '', multiple = true): Ref<string> {
  let currentValue = normalizeIdSearchValue(initialValue, multiple) ?? ''

  return customRef<string>((track, trigger) => ({
    get() {
      track()
      return currentValue
    },
    set(value) {
      const normalized = normalizeIdSearchValue(value, multiple)
      if (normalized === null) {
        Message.warning({
          id: 'mango-id-search-input-warning',
          content: multiple ? 'ID 请输入正整数，多个 ID 用逗号或顿号分隔' : 'ID 只能输入正整数',
        })
        trigger()
        return
      }
      currentValue = normalized
      trigger()
    },
  }))
}
