import { http, type Response } from '@/api/http'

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

export function getNotificationSubscriptions(token: string): Promise<Response<NotificationSubscriptionCatalog>> {
  return http<NotificationSubscriptionCatalog>({ method: 'GET', url: '/user/info/notification-subscriptions', data: () => ({}),
    headers: { Authorization: token } })
}
