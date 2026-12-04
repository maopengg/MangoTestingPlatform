import { defineStore } from 'pinia'
import { getSystemCacheDataKeyValue, type MethodCacheGroup, type MethodCacheNode } from '@/api/system/operations/cache-data'
import { mergeUiMethodCatalog } from '@/utils/assertion/assertion-catalog'

interface SelectValueState {
  data: MethodCacheGroup[]
  dataList: MethodCacheNode[]
  webOpe: MethodCacheNode[]
  androidOpe: MethodCacheNode[]
  iosOpe: MethodCacheNode[]
  assAndroid: MethodCacheNode[]
  assWeb: MethodCacheNode[]
  assIos: MethodCacheNode[]
  ass: MethodCacheGroup[]
}

let selectValueRequest: Promise<void> | null = null

export const useSelectValueStore = defineStore('get-select-value', {
  state: (): SelectValueState => ({
    data: [],
    dataList: [],
    webOpe: [],
    androidOpe: [],
    iosOpe: [],
    assAndroid: [],
    assWeb: [],
    assIos: [],
    ass: [],
  }),
  getters: {},
  actions: {
    getSelectValue() {
      if (selectValueRequest) {
        return selectValueRequest
      }
      selectValueRequest = Promise.all([
        getSystemCacheDataKeyValue('select_value'),
        getSystemCacheDataKeyValue('ass_select_value'),
      ])
        .then(([operations, assertions]) => {
          this.data = mergeUiMethodCatalog(
            Array.isArray(operations.data) ? operations.data : [],
            Array.isArray(assertions.data) ? assertions.data : []
          )
          this.dataList = []
          const appendChildren = (items: MethodCacheNode[]) => {
            for (const item of items) {
              if (!item) continue
              this.dataList.push(item)
              if (Array.isArray(item.children)) {
                appendChildren(item.children)
              }
            }
          }
          appendChildren(this.data)
          this.webOpe = []
          this.androidOpe = []
          this.iosOpe = []
          this.assAndroid = []
          this.assWeb = []
          this.assIos = []
          this.ass = []
          this.data.forEach((item: MethodCacheGroup) => {
            const children = Array.isArray(item.children) ? item.children : []
            if (item.value === 'web') {
              this.webOpe.push(...children)
            } else if (item.value === 'android') {
              this.androidOpe.push(...children)
            } else if (item.value === 'ios') {
              this.iosOpe.push(...children)
            } else if (item.value === 'ass_android') {
              this.assAndroid.push(...children)
            } else if (item.value === 'ass_web') {
              this.assWeb.push(...children)
            } else if (item.value === 'ass_ios') {
              this.assIos.push(...children)
            } else {
              this.ass.push(item)
              this.assAndroid.push(item)
              this.assWeb.push(item)
              this.assIos.push(item)
            }
          })
        })
        .catch(console.log)
        .finally(() => {
          selectValueRequest = null
        })
      return selectValueRequest
    },
    getOperationOptions(pageType: string | number) {
      const type = Number(pageType)
      if (type === 0) return this.webOpe
      if (type === 3) return this.iosOpe
      return this.androidOpe
    },
    getAssertionOptions(pageType: string | number) {
      const type = Number(pageType)
      if (type === 0) return this.assWeb
      if (type === 3) return this.assIos
      return this.assAndroid
    },
    getSelectLabel(value: string): string | undefined {
      // 如果数据为空，则调用初始化函数
      if (!this.dataList || this.dataList.length === 0) {
        this.getSelectValue()
      }
      return this.dataList.find((item: MethodCacheNode) => item.value === value)?.label
    },
    findItemByValue(value: string): MethodCacheNode | undefined {
      // 检查数据是否存在
      if (!this.data || !Array.isArray(this.data)) {
        return undefined
      }

      const findItem = (data: MethodCacheNode[], targetValue: string): MethodCacheNode | undefined => {
        if (!data || !Array.isArray(data)) {
          return undefined
        }

        for (let i = 0; i < data.length; i++) {
          const item = data[i]
          if (!item) continue

          // 检查children是否存在且为数组
          if (item.children && Array.isArray(item.children)) {
            // 在children中查找
            for (let j = 0; j < item.children.length; j++) {
              const childItem = item.children[j]
              if (childItem && childItem.value === targetValue) {
                return childItem
              }
            }
            // 递归查找子项的children（如果存在）
            const foundChild = findItem(item.children, targetValue)
            if (foundChild) {
              return foundChild
            }
          }
        }
        return undefined
      }

      return findItem(this.data, value)
    },

    /**
     * 根据子项的值查找所属的顶级对象的label
     * @param value 子项的值
     * @returns 顶级对象的label，如果未找到则返回undefined
     */
    getTopLevelLabelByValue(value: string): MethodCacheGroup | undefined {
      // 检查数据是否存在
      if (!this.data || !Array.isArray(this.data)) {
        return undefined
      }

      // 遍历所有顶级对象
      for (const topLevelItem of this.data) {
        // 检查当前顶级对象是否匹配
        if (topLevelItem.value === value) {
          return topLevelItem
        }

        // 检查当前顶级对象的子项是否包含目标值
        if (topLevelItem.children && Array.isArray(topLevelItem.children)) {
          // 在子项中查找
          const foundChild = topLevelItem.children.find((child) => child.value === value)
          if (foundChild) {
            return topLevelItem
          }

          // 递归检查嵌套的子项
          const findInNestedChildren = (children: MethodCacheNode[]): boolean => {
            for (const child of children) {
              if (child.value === value) {
                return true
              }
              // 如果子项还有自己的子项，继续递归查找
              if (
                child.children &&
                Array.isArray(child.children) &&
                findInNestedChildren(child.children)
              ) {
                return true
              }
            }
            return false
          }

          if (findInNestedChildren(topLevelItem.children)) {
            return topLevelItem
          }
        }
      }

      return undefined
    },
  },
  presist: {
    enable: true,
    resetToState: true,
  },
})
