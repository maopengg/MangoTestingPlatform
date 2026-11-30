import { get } from '@/api/http'

export function getNotificationSubscriptions(token: string) {
  return get<unknown>({ url: '/user/info/notification-subscriptions', data: () => ({}),
    headers: { Authorization: token } })
}
