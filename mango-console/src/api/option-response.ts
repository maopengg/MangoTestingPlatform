import type { Response } from '@/api/http'

export type ApiOption = {
  value: string | number
  label: string
  children?: ApiOption[]
}

export type ProjectApiOption = Omit<ApiOption, 'value'> & { value: ApiOption['value'] | null }

function readApiOption(value: unknown): ApiOption {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('选项格式不正确')
  const row: Record<string, unknown> = { ...value }
  const id = row.value
  if (!(typeof id === 'number' && Number.isFinite(id)) &&
      !(typeof id === 'string' && id.length > 0)) throw new Error('选项值格式不正确')
  if (typeof row.label !== 'string') throw new Error('选项名称格式不正确')
  const children = row.children === undefined ? undefined : readApiOptions(row.children)
  return { ...row, value: id, label: row.label,
    ...(children === undefined ? {} : { children }) }
}

export function readApiOptions(value: unknown): ApiOption[] {
  if (!Array.isArray(value)) throw new Error('选项列表格式不正确')
  return value.map(readApiOption)
}

export function readApiOptionResponse<T extends ApiOption>(response: Response<T[]>): Response<T[]> {
  if (response.code !== 200) throw new Error(response.msg || '选项读取失败')
  readApiOptions(response.data)
  return response
}

export function readProjectOptionResponse(
  response: Response<ProjectApiOption[]>
): Response<ProjectApiOption[]> {
  if (response.code !== 200) throw new Error(response.msg || '项目选项读取失败')
  if (!Array.isArray(response.data)) throw new Error('项目选项格式不正确')
  response.data.forEach(option => {
    if (option?.value !== null || typeof option.label !== 'string') readApiOption(option)
  })
  return response
}
