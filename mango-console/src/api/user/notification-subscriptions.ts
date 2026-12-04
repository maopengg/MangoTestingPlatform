import { get } from '@/api/http'

export interface NotificationSubscription {
  key: string
  group: string
  name: string
  description: string
  configurable: boolean
  default_enabled: true
  enabled: boolean
}

export interface NotificationSubscriptionCatalog { items: NotificationSubscription[] }

export function getNotificationSubscriptions(token: string) {
  return get<NotificationSubscriptionCatalog>({ url: '/user/info/notification-subscriptions', data: () => ({}),
    headers: { Authorization: token } })
}
