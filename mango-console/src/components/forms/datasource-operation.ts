import { parseLosslessJson, stringifyLosslessJson } from '@/utils/serialization/lossless-json'

export type OperationKind = 'sql' | 'es' | 'redis' | 'unknown'
export interface OperationDraft {
  raw: string
  method: string
  path: string
  params: string
  body: string
  bodyFormat: string
  command: string
  args: string
  sql: string
  parameters: string
  extras: Record<string, unknown>
}
export interface OperationEditorSnapshot { draft: OperationDraft; rawMode: boolean; pending: boolean }

export function operationKind(dbType?: number): OperationKind {
  if (dbType === 20) return 'es'
  if (dbType === 10) return 'redis'
  if (dbType !== undefined && [0, 1, 2, 3, 4].includes(dbType)) return 'sql'
  return 'unknown'
}

export function objectJson(text: string): Record<string, unknown> {
  const value = parseLosslessJson(text)
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw Error('请输入JSON对象')
  return value as Record<string, unknown>
}

export function operationDraft(text: string, kind: OperationKind): OperationDraft {
  const draft: OperationDraft = { raw: text, method: 'POST', path: '', params: '{}', body: '',
    bodyFormat: 'json', command: '', args: '[]', sql: '', parameters: '{}', extras: {} }
  if (!text.trim()) return draft
  if (kind === 'sql' && !text.trimStart().startsWith('{')) { draft.sql = text; return draft }
  if (kind === 'redis' && !text.trimStart().startsWith('{')) {
    // 旧命令不能按空格拆分重写，保留原文让用户在原始配置模式中使用。
    throw Error('旧Redis命令按原文保留，可在原始配置中编辑，或手动迁移为Command与Args')
  }
  const value = objectJson(text)
  draft.extras = { ...value }
  if (kind === 'es') {
    const legacy = typeof value.index === 'string' && 'query' in value && !('method' in value)
    draft.method = legacy ? 'POST' : String(value.method ?? 'POST')
    draft.path = legacy ? `/${value.index}/_search` : String(value.path ?? '')
    draft.params = stringifyLosslessJson(value.params ?? {}, 2)
    draft.bodyFormat = String(value.body_format ?? 'json')
    const body = legacy ? value.query : value.body
    draft.body = body == null ? '' : draft.bodyFormat === 'ndjson' ? String(body) : stringifyLosslessJson(body, 2)
    for (const key of ['method', 'path', 'params', 'body', 'body_format', ...(legacy ? ['index', 'query'] : [])]) delete draft.extras[key]
  } else if (kind === 'redis') {
    draft.command = String(value.command ?? '')
    draft.args = stringifyLosslessJson(value.args ?? [], 2)
    delete draft.extras.command; delete draft.extras.args
  } else if (kind === 'sql') {
    draft.sql = String(value.sql ?? '')
    draft.parameters = stringifyLosslessJson(value.parameters ?? {}, 2)
    delete draft.extras.sql; delete draft.extras.parameters
  }
  return draft
}

export function serializeOperation(draft: OperationDraft, kind: OperationKind, raw = false): string {
  if (raw || kind === 'unknown') {
    if (!draft.raw.trim()) throw Error('请填写操作内容')
    if (kind === 'es' || draft.raw.trimStart().startsWith('{')) objectJson(draft.raw)
    return draft.raw
  }
  if (kind === 'es') {
    if (!draft.path.trim()) throw Error('请填写ES Path')
    const body = !draft.body.trim() ? null : draft.bodyFormat === 'ndjson' ? draft.body : parseLosslessJson(draft.body)
    if (draft.bodyFormat === 'ndjson' && draft.body.trim()) {
      for (const line of draft.body.trim().split('\n')) parseLosslessJson(line)
    }
    return stringifyLosslessJson({ ...draft.extras, method: draft.method, path: draft.path,
      params: objectJson(draft.params), body, ...(draft.bodyFormat === 'ndjson' ? { body_format: 'ndjson' } : {}) }, 2)
  }
  if (kind === 'redis') {
    if (!draft.command.trim() || /\s/.test(draft.command.trim())) throw Error('请填写单个命令名称，参数放入Args')
    const args = parseLosslessJson(draft.args)
    if (!Array.isArray(args)) throw Error('Redis Args必须是JSON数组')
    return stringifyLosslessJson({ ...draft.extras, command: draft.command.trim().toUpperCase(), args }, 2)
  }
  if (!draft.sql.trim()) throw Error('请填写SQL')
  const parameters = objectJson(draft.parameters)
  return Object.keys(parameters).length || Object.keys(draft.extras).length
    ? stringifyLosslessJson({ ...draft.extras, sql: draft.sql, parameters }, 2) : draft.sql
}
