import type { NotificationSubscription } from '@/api/user/notification-subscriptions'

export function readNotificationSubscriptions(response: unknown): NotificationSubscription[] {
  if (!response || typeof response !== 'object' || !('code' in response) ||
      response.code !== 200 || !('data' in response)) throw Error('操作未成功')
  const { data } = response
  if (!data || typeof data !== 'object' || !('items' in data)) throw Error('通知订阅格式不正确')
  const { items } = data
  if (!Array.isArray(items) || items.length > 100) throw Error('通知订阅目录格式不正确')
  const seen = new Set<string>()
  return items.map((item: unknown) => {
    if (!item || typeof item !== 'object') throw Error('通知订阅项格式不正确')
    const row = item as Record<string, unknown>
    const { key, group, name, description, enabled, configurable, default_enabled } = row
    if (typeof key !== 'string' || !key || typeof group !== 'string' || !group ||
        typeof name !== 'string' || !name || typeof description !== 'string' || !description) {
      throw Error('通知订阅说明不正确')
    }
    if (seen.has(key) || typeof enabled !== 'boolean' || typeof configurable !== 'boolean' ||
        default_enabled !== true || (!configurable && !enabled)) throw Error('通知订阅状态不正确')
    seen.add(key)
    return { key, group, name, description, configurable, default_enabled, enabled }
  })
}

export function subscriptionDisabledKeys(items: NotificationSubscription[], key?: string, enabled = true): string[] {
  if (key !== undefined && !items.some(item => item.key === key && item.configurable)) throw Error('该通知不可退订')
  return items.filter(item => item.configurable && !(item.key === key ? enabled : item.enabled))
    .map(item => item.key).sort()
}
