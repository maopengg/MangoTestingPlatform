import type { EntityRecord, StatusLog } from './types'
export function enumTitle(
  options: Array<{ value: string | number; label: string }> = [],
  value: unknown
) {
  return options.find((item) => Number(item.value) === Number(value))?.label || String(value ?? '-')
}
export function statusSourceColor(value: unknown) {
  const colors: Record<number, string> = {
    0: 'gray',
    1: 'arcoblue',
    2: 'purple',
    3: 'orange',
    4: 'cyan',
    5: 'blue',
  }
  return colors[Number(value)] || 'gray'
}
export const formatStatusTime = (value?: string) =>
  value ? value.replace('T', ' ').replace(/\.\d+(?=\+|Z|$)/, '') : '-'
export const formatStatusReference = (record: StatusLog) =>
  !record.source_record_type
    ? '-'
    : record.source_record_id
    ? `${record.source_record_type} #${record.source_record_id}`
    : record.source_record_type
export function statusTooltip(
  record: EntityRecord,
  options: Array<{ value: string | number; label: string }>
) {
  const source =
    options.find((item) => Number(item.value) === Number(record.status_change_source))?.label ||
    '历史来源未知'
  return `来源：${source}；原因：${
    record.status_change_reason || '未记录原因'
  }；时间：${formatStatusTime(record.status_changed_at)}`
}
