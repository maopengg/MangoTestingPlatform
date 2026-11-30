import type { TableColumnData } from '@arco-design/web-vue'

export const workflowOptions = [
  { key: 1, title: '需求池' },
  { key: 2, title: '需求就绪' },
  { key: 8, title: '待开发' },
  { key: 3, title: '开发中' },
  { key: 4, title: '待提测' },
  { key: 5, title: '测试中' },
  { key: 6, title: 'PM验收' },
  { key: 9, title: '待发布' },
  { key: 10, title: '已发布' },
]
export const dateFields = [
  { key: 'planned_start_date', title: '计划开始' },
  { key: 'planned_submit_date', title: '计划提测' },
  { key: 'planned_release_date', title: '计划上线' },
  { key: 'customer_deadline_date', title: 'DDL（客户要求上线）' },
  { key: 'committed_release_date', title: '承诺上线' },
] as const

export const caseColumns: TableColumnData[] = [
  {
    title: '用例编号',
    dataIndex: 'case_no',
    slotName: 'case_no',
    width: 140,
    ellipsis: true,
    tooltip: true,
  },
  { title: '用例标题', dataIndex: 'title', width: 360, ellipsis: true, tooltip: true },
  {
    title: '优先级',
    dataIndex: 'priority',
    slotName: 'case_priority',
    width: 100,
    align: 'center',
  },
  { title: '负责人', dataIndex: 'owner.name', width: 140, ellipsis: true, tooltip: true },
  {
    title: '操作',
    dataIndex: 'operations',
    slotName: 'case_operations',
    width: 120,
    fixed: 'right',
    align: 'center',
  },
]
export const casePickerColumns: TableColumnData[] = caseColumns
  .filter((item) => item.dataIndex !== 'operations')
  .map((item) => ({ ...item, slotName: item.dataIndex === 'priority' ? 'priority' : undefined }))

export const issueTypeOptions = [
  { value: 0, label: 'User Story' },
  { value: 1, label: 'Task' },
  { value: 2, label: 'Bug Fix' },
  { value: 3, label: 'Technical' },
]

export const requirementCategoryOptions = [
  { value: 0, label: '产品迭代' },
  { value: 1, label: '客户需求' },
  { value: 2, label: 'AI' },
  { value: 3, label: 'Oncall转' },
  { value: 4, label: '技术债/技术优化' },
]

export const taskTypeOptions = [
  { value: 0, label: '产品' },
  { value: 1, label: '前端' },
  { value: 2, label: '后端' },
  { value: 3, label: '数据' },
  { value: 4, label: '联调' },
  { value: 5, label: 'QA' },
  { value: 6, label: 'UI' },
  { value: 7, label: '发布' },
  { value: 8, label: '其他' },
]

export const taskStatusOptions = [
  { value: 0, label: '待开始' },
  { value: 1, label: '进行中' },
  { value: 2, label: '已完成' },
  { value: 3, label: '已取消' },
]

export const selfTestOptions = [
  { value: 0, label: '未开始' },
  { value: 1, label: '已通过' },
  { value: 2, label: '失败' },
  { value: 3, label: '不适用' },
]

export const taskColumns: TableColumnData[] = [
  { title: '顺序', dataIndex: 'sort_order', slotName: 'task_sort', width: 72, align: 'center' },
  { title: '任务名称', dataIndex: 'name', slotName: 'task_name', width: 240 },
  { title: '类型', dataIndex: 'task_type', slotName: 'task_type', width: 110, align: 'center' },
  { title: '状态', dataIndex: 'status', slotName: 'task_status', width: 110, align: 'center' },
  { title: '负责人', dataIndex: 'owner', slotName: 'task_owner', width: 150 },
  {
    title: '计划开始',
    dataIndex: 'planned_start_date',
    slotName: 'task_start',
    width: 140,
    align: 'center',
  },
  {
    title: '计划结束',
    dataIndex: 'planned_end_date',
    slotName: 'task_end',
    width: 140,
    align: 'center',
  },
  {
    title: '预估人天',
    dataIndex: 'estimated_person_days',
    slotName: 'task_estimated',
    width: 120,
    align: 'center',
  },
  {
    title: '实际人天',
    dataIndex: 'actual_person_days',
    slotName: 'task_actual',
    width: 120,
    align: 'center',
  },
  {
    title: '开发自测',
    dataIndex: 'self_test_status',
    slotName: 'task_self_test',
    width: 120,
    align: 'center',
  },
  {
    title: '操作',
    dataIndex: 'operations',
    slotName: 'task_operations',
    width: 120,
    fixed: 'right',
    align: 'center',
  },
]

export const planColumns: TableColumnData[] = [
  {
    title: '计划名称',
    dataIndex: 'name',
    slotName: 'plan_name',
    width: 260,
    ellipsis: true,
    tooltip: true,
  },
  { title: '状态', dataIndex: 'status', slotName: 'plan_status', width: 100, align: 'center' },
  { title: '负责人', dataIndex: 'owner.name', width: 140, ellipsis: true, tooltip: true },
  {
    title: '执行进度',
    dataIndex: 'execution_stats',
    slotName: 'plan_progress',
    width: 150,
    align: 'center',
  },
  {
    title: '通过率',
    dataIndex: 'execution_stats',
    slotName: 'plan_pass_rate',
    width: 110,
    align: 'center',
  },
]

export const defectColumns: TableColumnData[] = [
  { title: '缺陷编号', dataIndex: 'defect_no', width: 160, ellipsis: true, tooltip: true },
  { title: '缺陷标题', dataIndex: 'title', width: 320, ellipsis: true, tooltip: true },
  { title: '状态', dataIndex: 'status', slotName: 'defect_status', width: 110, align: 'center' },
  {
    title: '严重程度',
    dataIndex: 'severity',
    slotName: 'defect_severity',
    width: 110,
    align: 'center',
  },
  { title: '负责人', dataIndex: 'assignee.name', width: 140, ellipsis: true, tooltip: true },
]
