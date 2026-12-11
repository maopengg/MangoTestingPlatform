import { isLosslessJsonNumber, parseLosslessJson, stringifyLosslessJson } from '@/utils/serialization/lossless-json'

type HeaderRow = { name: string; value: unknown }

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

function headerRow(entry: unknown): HeaderRow | null {
  if (Array.isArray(entry) && entry.length === 2 && typeof entry[0] === 'string') {
    return { name: entry[0], value: entry[1] }
  }
  if (!isRecord(entry) || !('value' in entry)) return null
  const name = entry.name ?? entry.key
  return typeof name === 'string' ? { name, value: entry.value } : null
}

export function readHttpHeaders(data: unknown) {
  let payload = data
  if (typeof data === 'string') {
    if (!data.trim()) return { rows: [], raw: '', payload: null }
    try {
      payload = parseLosslessJson(data)
    } catch {
      return { rows: [], raw: data, payload: data }
    }
  }
  if (Array.isArray(payload)) {
    const rows = payload.map(headerRow).filter((row): row is HeaderRow => row !== null)
    if (rows.length === payload.length) return { rows, raw: '', payload }
  } else if (isRecord(payload) && !isLosslessJsonNumber(payload)) {
    const rows = Object.entries(payload).map(([name, value]) => ({ name, value }))
    return { rows, raw: '', payload }
  }
  return { rows: [], raw: payload == null ? '' : formatHttpHeaderValue(payload), payload }
}

export function formatHttpHeaderValue(value: unknown): string {
  if (typeof value === 'string') return value || '""'
  if (Array.isArray(value) && value.length) return value.map(formatHttpHeaderValue).join('\n')
  return stringifyLosslessJson(value) || 'null'
}
