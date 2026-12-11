from channels.db import database_sync_to_async

from src.apps.system.services.catalog.notification import NotificationCatalog
from src.apps.user.selectors.querysets import UserQuerySelector
from src.apps.user.services.preferences.notification_subscriptions import NotificationSubscriptionService
from src.common.logging import log


class WebNotificationSubscriptions:
    @classmethod
    async def resolve(cls, payload, recipient_id):
        event = payload.get('feedback')
        if not isinstance(event, dict) or event.get('subscription_key') not in NotificationCatalog.configurable_keys():
            return payload
        try:
            return await database_sync_to_async(cls.apply)(payload, recipient_id)
        except Exception:
            # 只静默主动提醒，原业务包仍交付，不能阻断结果回传和状态收口。
            log.system.exception('event=notification_subscription_read_failed')
            return {**payload, 'feedback': {**event, 'notification_enabled': False}}

    @staticmethod
    def apply(payload, recipient_id):
        event = payload.get('feedback')
        if not isinstance(event, dict) or event.get('subscription_key') not in NotificationCatalog.configurable_keys():
            return payload
        user = UserQuerySelector.user().only('config').filter(pk=recipient_id).first()
        enabled = user is not None and event['subscription_key'] not in NotificationSubscriptionService.disabled(user)
        return {**payload, 'feedback': {**event, 'notification_enabled': enabled}}
