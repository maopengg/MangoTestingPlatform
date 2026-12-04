import type { FormItem } from '@/types/components'

// 取出表单中的数据
export function transformData(data: FormItem[]) {
  const result: Record<string, unknown> = {}
  data.forEach((item) => {
    if (item.value._value === 0) {
      result[item.key] = 0
    } else {
      result[item.key] = item.value._value || null
    }
  })
  return result
}

type KeyValueObject = {
  [key: string]: unknown
}

export function getFormItems1(formItems: FormItem[]): KeyValueObject {
  return formItems.reduce((obj: KeyValueObject, item) => {
    if (item.value === '' || item.value === null) {
      obj[item.key] = null
    } else {
      obj[item.key] = item.value
    }
    return obj
  }, {})
}

export function getFormItems(formItems: FormItem[]): KeyValueObject {
  const obj: KeyValueObject = {}
  formItems.forEach((item) => {
    // 特殊处理多选框，过滤掉空字符串
    if ((item.type === 'select' || item.searchOperator === 'in') && Array.isArray(item.value)) {
      // 过滤掉空字符串和无效值
      const filteredValues = item.value.filter((val) => val !== '' && val != null)
      const queryKey = item.searchOperator === 'in' ? `${item.key}__in` : item.key
      obj[queryKey] =
        filteredValues.length > 0
          ? item.searchOperator === 'in'
            ? filteredValues.join(',')
            : filteredValues
          : null
    }
    // 特殊处理input-tag类型，确保它作为数组发送
    else if (item.type === 'input-tag') {
      // 确保input-tag的值是数组格式
      if (Array.isArray(item.value)) {
        // 过滤掉空字符串
        const filteredValues = item.value.filter((val) => val !== '' && val != null)
        obj[item.key] = filteredValues.length > 0 ? filteredValues : []
      } else if (typeof item.value === 'string' && item.value.trim() !== '') {
        // 如果是字符串且非空，则转为包含单个元素的数组
        obj[item.key] = [item.value.trim()]
      } else {
        // 其他情况（空字符串或null）设置为空数组
        obj[item.key] = []
      }
    } else if (item.value === '') {
      obj[item.key] = null
    } else {
      obj[item.key] = item.value
    }
  })
  return obj
}
