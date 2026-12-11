import { FormItem } from '@/types/components'
import { enableMultiSelectSearch } from '@/utils/search/search-condition'
import { createIdSearchValue } from '@/components/table/config/id-search'
import { reactive, ref } from 'vue'
import { Message } from '@arco-design/web-vue'
import { useTableIndexColumn, useTableColumn } from '@/hooks/table/table'
import { updateUserColumn } from '@/components/table/config/update-user'

export const publicationTabs = [
  { key: 'all', title: '全部' },
  { key: 'unpublished', title: '编辑态' },
  { key: 'prepublished', title: '预发布' },
  { key: 'published', title: '已发布' },
]

const bindingSearchOptions = [
  { value: 'bound', label: '已手动绑定' },
  { value: 'unbound', label: '未手动绑定' },
]

export function createConditionItems(): FormItem[] {
  const fields: Array<Omit<FormItem, 'disabled'>> = [
    {
      key: 'id',
      label: 'ID',
      type: 'input',
      placeholder: '请输入用例ID',
      value: createIdSearchValue(),
      reset: function () {
        this.value = ''
      },
    },
    {
      key: 'name',
      label: '用例名称',
      type: 'input',
      placeholder: '请输入用例名称',
      value: ref(''),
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
      key: 'module',
      label: '模块名称',
      value: ref(''),
      type: 'select',
      placeholder: '请选择模块名称',
      optionItems: [],
      reset: function () {},
    },
    {
      key: 'level',
      label: '优先级',
      value: ref(''),
      type: 'select',
      placeholder: '请选择优先级',
      optionItems: [],
      reset: function () {},
    },
    {
      key: 'scenario_layer',
      label: '测试层级',
      value: ref(''),
      type: 'select',
      placeholder: '请选择测试层级',
      optionItems: [],
      reset: function () {},
    },
    {
      key: 'scenario_type',
      label: '验证类型',
      value: ref(''),
      type: 'select',
      placeholder: '请选择验证类型',
      optionItems: [],
      reset: function () {},
    },
    {
      key: 'scenario_tags',
      label: '执行场景',
      value: ref([]),
      type: 'select',
      placeholder: '请选择执行场景',
      optionItems: [],
      reset: function () {
        this.value = []
      },
    },
    {
      key: 'case_people',
      label: '用例负责人',
      value: ref([]),
      type: 'select',
      multiple: true,
      searchOperator: 'in',
      placeholder: '请选择用例负责人',
      optionItems: [],
      reset: function () {
        this.value = []
      },
    },
    {
      key: 'create_date_range',
      label: '创建时间',
      type: 'date-range',
      value: ref<string[]>([]),
      reset: function () {
        this.value = []
      },
    },
    {
      key: 'execution_configuration',
      label: '执行配置',
      value: ref([]),
      type: 'select',
      placeholder: '请选择执行配置',
      optionItems: [],
      reset: function () {
        this.value = []
      },
    },
    {
      key: 'scheduled_task',
      label: '手动绑定状态',
      value: ref(''),
      type: 'select',
      placeholder: '请选择手动绑定状态',
      optionItems: bindingSearchOptions,
      reset: function () {
        this.value = ''
      },
    },
    {
      key: 'status',
      label: '测试结果',
      value: ref([]),
      type: 'select',
      multiple: true,
      searchOperator: 'in',
      placeholder: '请选择测试结果',
      optionItems: [],
      reset: function () {
        this.value = []
      },
    },
  ]
  const conditionItems = reactive(fields)
  enableMultiSelectSearch(conditionItems)
  return conditionItems
}
export function createMetadataFormItems(): FormItem[] {
  return [
    {
      label: '项目/产品',
      key: 'project_product',
      value: ref(''),
      placeholder: '请选择项目名称',
      required: true,
      type: 'cascader',
      validator: function () {
        if (!this.value && this.value !== 0) {
          Message.error(this.placeholder || '')
          return false
        }
        return true
      },
    },
    {
      label: '模块名称',
      key: 'module',
      value: ref(''),
      placeholder: '请选择测试模块名称',
      required: true,
      type: 'select',
      validator: function () {
        if (!this.value) {
          Message.error(this.placeholder || '')
          return false
        }
        return true
      },
    },
    {
      label: '用例名称',
      key: 'name',
      value: ref(''),
      type: 'input',
      required: true,
      placeholder: '请输入用例名称',
      validator: function () {
        if (!this.value) {
          Message.error(this.placeholder || '')
          return false
        }
        return true
      },
    },
    {
      label: '优先级',
      key: 'level',
      value: ref(''),
      type: 'select',
      required: true,
      placeholder: '请设置优先级',
      validator: function () {
        // @ts-ignore
        if (!this.value && this.value !== 0) {
          Message.error(this.placeholder || '')
          return false
        }
        return true
      },
    },
    {
      label: '测试层级',
      key: 'scenario_layer',
      value: ref(0),
      type: 'select',
      required: true,
      placeholder: '请选择测试层级',
      reset: function () {
        this.value = 0
      },
      validator: function () {
        // @ts-ignore
        if (!this.value && this.value !== 0) {
          Message.error(this.placeholder || '')
          return false
        }
        return true
      },
    },
    {
      label: '验证类型',
      key: 'scenario_type',
      value: ref(0),
      type: 'select',
      required: true,
      placeholder: '请选择验证类型',
      reset: function () {
        this.value = 0
      },
      validator: function () {
        // @ts-ignore
        if (!this.value && this.value !== 0) {
          Message.error(this.placeholder || '')
          return false
        }
        return true
      },
    },
    {
      label: '执行场景',
      key: 'scenario_tags',
      value: ref([]),
      type: 'select',
      required: true,
      placeholder: '请选择执行场景',
      reset: function () {
        this.value = []
      },
      validator: function () {
        if (!Array.isArray(this.value) || this.value.length === 0) {
          Message.error(this.placeholder || '')
          return false
        }
        return true
      },
    },
    {
      label: '场景描述',
      key: 'scenario_description',
      value: ref(''),
      type: 'textarea',
      placeholder: 'Given 前置条件\nWhen 用户执行某个行为\nThen 应得到某个结果',
      reset: function () {
        this.value = ''
      },
    },
    {
      label: '用例负责人',
      key: 'case_people',
      value: ref(''),
      type: 'select',
      required: true,
      placeholder: '请设置用例负责人',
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

export const caseTableScrollX = 2580

export const tableColumns = useTableColumn([
  { ...useTableIndexColumn(), align: 'center' },
  {
    title: '用例名称',
    key: 'name',
    dataIndex: 'name',
    align: 'left',
    width: 300,
    ellipsis: true,
    tooltip: true,
  },
  {
    title: '场景描述',
    key: 'scenario_description',
    dataIndex: 'scenario_description',
    align: 'left',
    width: 220,
    ellipsis: true,
    tooltip: true,
  },
  {
    title: '负责人',
    key: 'case_people',
    dataIndex: 'case_people',
    width: 80,
  },
  {
    title: '结果',
    key: 'status',
    dataIndex: 'status',
    width: 100,
  },
  {
    title: '测试层级',
    key: 'scenario_layer',
    dataIndex: 'scenario_layer',
    align: 'left',
    width: 120,
  },
  {
    title: '执行场景',
    key: 'scenario_tags',
    dataIndex: 'scenario_tags',
    align: 'left',
    width: 180,
  },
  {
    title: '验证类型',
    key: 'scenario_type',
    dataIndex: 'scenario_type',
    align: 'left',
    width: 100,
  },
  {
    title: '发布状态',
    key: 'publication_status',
    dataIndex: 'publication_status',
    width: 100,
  },
  {
    title: '执行配置',
    key: 'execution_configuration',
    dataIndex: 'execution_configuration',
    width: 180,
    align: 'left',
  },
  {
    title: '测试点',
    key: 'test_point_count',
    dataIndex: 'test_point_count',
    width: 120,
    align: 'center',
  },
  {
    title: '优先级',
    key: 'level',
    dataIndex: 'level',
    width: 80,
  },
  {
    title: '调用顺序',
    key: 'case_flow',
    dataIndex: 'case_flow',
    align: 'left',
    width: 240,
    ellipsis: true,
    tooltip: true,
  },
  { ...updateUserColumn(), key: 'update_user' },
  {
    title: '更新时间',
    key: 'update_time',
    dataIndex: 'update_time_display',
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
    title: '模块',
    key: 'module',
    dataIndex: 'module',
    align: 'left',
    width: 240,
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

export const configurationColumns = [
  { title: '配置类型', slotName: 'kind', width: 110, align: 'center' as const },
  { title: '所在位置', dataIndex: 'location', width: 330, ellipsis: true, tooltip: true },
  { title: '执行环境', slotName: 'environments', width: 180, align: 'center' as const, ellipsis: true, tooltip: true },
  { title: '内容（展开查看完整配置）', slotName: 'content', ellipsis: true, tooltip: true },
  { title: '状态', slotName: 'enabled', width: 80, align: 'center' as const },
]
