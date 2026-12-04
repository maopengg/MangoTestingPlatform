export const activeRunStatuses = new Set([
  'created',
  'prechecking',
  'waiting_executor',
  'queued',
  'starting',
  'running',
  'stopping',
  'aggregating',
])

export const runStatusTitle: Record<string, string> = {
  created: '已创建',
  prechecking: '预检中',
  waiting_executor: '等待执行器',
  queued: '排队中',
  starting: '启动中',
  running: '运行中',
  stopping: '停止中',
  aggregating: '汇总中',
  completed: '已完成',
  partial: '部分完成',
  failed: '执行失败',
  stopped: '已停止',
  cancelled: '已取消',
  timeout: '已超时',
}

export const verdictTitle: Record<string, string> = {
  not_evaluated: '未判定',
  passed: '通过',
  failed: '不通过',
  invalid: '结果无效',
}

export function runStatusColor(value: string) {
  if (value === 'running') return 'blue'
  if (value === 'completed') return 'green'
  if (['failed', 'timeout'].includes(value)) return 'red'
  if (['stopping', 'partial'].includes(value)) return 'orange'
  return 'gray'
}

export function runVerdictColor(value: string) {
  if (value === 'passed') return 'green'
  if (value === 'failed') return 'red'
  if (value === 'invalid') return 'orange'
  return 'gray'
}
