import type { FormItem } from '@/types/components'
import { enableMultiSelectSearch } from '@/utils/search/search-condition'
import { createIdSearchValue } from '@/components/table/config/id-search'
import { reactive, ref } from 'vue'
import { Message } from '@arco-design/web-vue'
import { useTableIndexColumn, useTableColumn } from '@/hooks/table/table'
import { createUpdateUserCondition, updateUserColumn } from '@/components/table/config/update-user'
import { getOptionId } from '@/utils/formatting/business-format'

export function createConditionItems(): FormItem[] {
  const fields: Array<Omit<FormItem, 'disabled'>> = [
    {
      key: 'id',
      label: 'ID',
      type: 'input',
      placeholder: '请输入ID',
      value: createIdSearchValue(),
      reset: function () {
        this.value = ''
      },
    },
    {
      key: 'project_product',
      label: '项目/产品',
      value: ref(''),
      type: 'cascader',
      placeholder: '请选择产品',
      optionItems: [],
      reset: function () {},
    },
    {
      key: 'project_product__api_client_type',
      label: '客户端',
      value: ref(''),
      type: 'select',
      placeholder: '请选择客户端',
      optionItems: [],
      reset: function () {},
    },
    createUpdateUserCondition(),
    {
      key: 'key',
      label: 'key',
      type: 'input',
      placeholder: '请输入key',
      value: ref(''),
      reset: function () {
        this.value = ''
      },
    },
    {
      key: 'value',
      label: 'value',
      type: 'input',
      placeholder: '请输入value',
      value: ref(''),
      reset: function () {
        this.value = ''
      },
    },
  ]
  const conditionItems = reactive(fields)
  return enableMultiSelectSearch(conditionItems)
}

export function createFormItems(): FormItem[] {
  return [
    {
      label: '项目/产品',
      key: 'project_product',
      value: ref(''),
      placeholder: '请选择项目名称',
      required: true,
      type: 'cascader',
      validator: function () {
        const product = getOptionId(this.value)
        if (product === null || product === undefined || product === '') {
          Message.error(this.placeholder || '')
          return false
        }
        return true
      },
    },
    {
      label: 'key',
      key: 'key',
      value: ref(''),
      type: 'input',
      required: true,
      placeholder: '请输入请求头的key',
      maxLength: 128,
      validator: function () {
        if (!this.value) {
          Message.error(this.placeholder || '')
          return false
        }
        return true
      },
    },
    {
      label: 'value',
      key: 'value',
      value: ref(''),
      type: 'textarea',
      required: true,
      placeholder: '请输入key的value值',
      validator: function () {
        if (!this.value) {
          Message.error(this.placeholder || '')
          return false
        }
        return true
      },
    },
  ]
}

export const tableColumns = useTableColumn([
  { ...useTableIndexColumn(), align: 'center' },
  {
    title: '客户端',
    key: 'client',
    dataIndex: 'client',
    width: 80,
  },
  {
    title: 'key',
    key: 'key',
    dataIndex: 'key',
    align: 'left',
    width: 200,
    ellipsis: true,
    tooltip: true,
  },
  {
    title: 'value',
    key: 'value',
    dataIndex: 'value',
    align: 'left',
    ellipsis: true,
    tooltip: true,
  },
  {
    title: '默认开启',
    key: 'status',
    dataIndex: 'status',
    width: 120,
  },
  { ...updateUserColumn(), key: 'update_user' },
  {
    title: '更新时间',
    key: 'update_time',
    dataIndex: 'update_time',
    width: 180,
  },
  {
    title: '项目/产品',
    key: 'project_product',
    dataIndex: 'project_product',
    align: 'left',
    width: 140,
    ellipsis: true,
    tooltip: true,
  },
  {
    title: '操作',
    key: 'actions',
    dataIndex: 'actions',
    fixed: 'right',
    width: 160,
  },
])
