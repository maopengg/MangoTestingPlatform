from src.apps.system.services.catalog.notification import NotificationCatalog
from src.apps.user.services.preferences.user_config import UserConfigService


class NotificationSubscriptionService:
    @staticmethod
    def disabled(user):
        value = UserConfigService.value(user, 'notification_subscriptions')
        if (not isinstance(value, dict) or value.get('version') != 1
                or not isinstance(value.get('disabled'), list)):
            return frozenset()
        # 目录退役或历史坏项不能让其他仍有效的关闭项失效；写入仍严格校验。
        valid = NotificationCatalog.configurable_keys()
        return frozenset(key for key in value['disabled'] if isinstance(key, str) and key in valid)

    @classmethod
    def read(cls, user):
        return {'items': NotificationCatalog.items(cls.disabled(user))}
