import { successResponse } from './records'

export interface NotificationSubscription {
  key: string
  group: string
  name: string
  description: string
  configurable: boolean
  default_enabled: boolean
  enabled: boolean
}

export function readNotificationSubscriptions(response: unknown): NotificationSubscription[] {
  const data = successResponse(response).data
  if (!data || typeof data !== 'object' || !('items' in data)) throw Error('通知订阅格式不正确')
  const items = (data as { items: unknown }).items
  if (!Array.isArray(items) || items.length > 100) throw Error('通知订阅目录格式不正确')
  const seen = new Set<string>()
  return items.map((item: unknown) => {
    if (!item || typeof item !== 'object') throw Error('通知订阅项格式不正确')
    const row = item as Record<string, unknown>
    for (const key of ['key', 'group', 'name', 'description']) {
      if (typeof row[key] !== 'string' || !(row[key] as string).length) throw Error('通知订阅说明不正确')
    }
    if (seen.has(row.key as string) || typeof row.enabled !== 'boolean' ||
        typeof row.configurable !== 'boolean' || row.default_enabled !== true ||
        (!row.configurable && !row.enabled)) throw Error('通知订阅状态不正确')
    seen.add(row.key as string)
    return { key: row.key as string, group: row.group as string, name: row.name as string,
      description: row.description as string, configurable: row.configurable,
      default_enabled: true, enabled: row.enabled }
  })
}

export function subscriptionDisabledKeys(items: NotificationSubscription[], key?: string, enabled = true): string[] {
  if (key !== undefined && !items.some(item => item.key === key && item.configurable)) throw Error('该通知不可退订')
  return items.filter(item => item.configurable && !(item.key === key ? enabled : item.enabled))
    .map(item => item.key).sort()
}
