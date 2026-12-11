from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from django.test import SimpleTestCase
from django.urls import resolve

from src.apps.system.services.catalog.notification import NotificationCatalog
from src.apps.system.services.websocket.subscriptions import WebNotificationSubscriptions
from src.apps.system.services.websocket.web_feedback import WebFeedbackService
from src.apps.user.api.views.user import UserViews
from src.apps.user.exceptions import UserError
from src.apps.user.middleware.permission import MenuActionPermission
from src.apps.user.services.preferences.notification_subscriptions import NotificationSubscriptionService
from src.apps.user.services.preferences.user_config import UserConfigService


class NotificationSubscriptionsTests(SimpleTestCase):
    def user(self, disabled=None, **fields):
        return SimpleNamespace(id=7, save=MagicMock(), config=[] if disabled is None else [
            UserConfigService._entry('notification_subscriptions', {'version': 1, 'disabled': disabled})], **fields)

    def test_default_and_new_topics_are_enabled_without_writing_users(self):
        for config in ([], {}, None):
            user = self.user()
            user.config = config
            items = NotificationSubscriptionService.read(user)['items']
            self.assertTrue(all(item['enabled'] and item['default_enabled'] for item in items))
            self.assertEqual(len({item['key'] for item in items}), len(items))
            user.save.assert_not_called()
        items = NotificationSubscriptionService.read(self.user(['report_result']))['items']
        self.assertEqual({item['key'] for item in items if not item['enabled']}, {'report_result'})

    def test_invalid_or_fixed_subscription_values_are_rejected(self):
        for value in ({'version': 2, 'disabled': []}, {'disabled': ['unknown']},
                      {'disabled': ['required']}, {'disabled': ['executor_default']},
                      {'disabled': ['task_result', 'task_result']}, {'disabled': [True]},
                      {'disabled': 'task_result'}, {'disabled': [], 'user_id': 8}):
            with self.subTest(value=value), self.assertRaises(UserError):
                UserConfigService._notification_value(value)

    def test_retired_or_malformed_saved_keys_do_not_reenable_valid_disabled_topics(self):
        user = self.user(['report_result', 'retired', {}, 'required'])
        self.assertEqual(NotificationSubscriptionService.disabled(user), {'report_result'})
        user.save.assert_not_called()

    def test_save_locks_latest_user_and_preserves_other_config_and_clear_restores_defaults(self):
        current = self.user()
        current.config = [UserConfigService._entry('interface', {'sideWidth': 230})]
        stale = self.user()
        with patch('src.apps.user.services.preferences.user_config.transaction.atomic'), \
                patch('src.apps.user.services.preferences.user_config.User.objects') as objects:
            objects.select_for_update.return_value.get.return_value = current
            UserConfigService.update(stale, [{'key': 'notification_subscriptions',
                                             'value': {'disabled': ['report_result', 'task_result']}}])
            objects.select_for_update.return_value.get.assert_called_once_with(pk=7)
            self.assertEqual(UserConfigService.value(stale, 'interface'), {'sideWidth': 230})
            self.assertEqual(NotificationSubscriptionService.disabled(stale), {'report_result', 'task_result'})
            UserConfigService.clear(stale, key='notification_subscriptions')
            self.assertFalse(NotificationSubscriptionService.disabled(stale))
            self.assertEqual(UserConfigService.value(stale, 'interface'), {'sideWidth': 230})

    def test_authenticated_personal_endpoint_does_not_take_another_user_id(self):
        view = resolve('/api/user/info/notification-subscriptions').func.cls()
        view.action = 'get_notification_subscriptions'
        request = SimpleNamespace(method='GET', user=None)
        self.assertFalse(MenuActionPermission().has_permission(request, view))
        for fields in ({'is_super_admin': False}, {'is_super_admin': True},
                       {'is_super_admin': False, 'role_id': 1}):
            user = self.user(**fields)
            request.user = SimpleNamespace(user_obj=user)
            request.query_params = {'user_id': 99}
            self.assertTrue(MenuActionPermission().has_permission(request, view))
            with patch.object(NotificationSubscriptionService, 'read', return_value={'items': []}) as read:
                self.assertEqual(UserViews().get_notification_subscriptions(request).data['code'], 200)
                read.assert_called_once_with(user)

    def test_delivery_checks_actual_recipient_and_preserves_raw_packet(self):
        payload = WebFeedbackService.decorate({'code': 200, 'msg': '完成', 'data': {'keep': [1]}}, 7,
                                               subscription_key='report_result')
        before = deepcopy(payload)
        with patch('src.apps.system.services.websocket.subscriptions.UserQuerySelector.user') as query:
            query.return_value.only.return_value.filter.return_value.first.return_value = self.user(['report_result'])
            muted = WebNotificationSubscriptions.apply(payload, 7)
            query.return_value.only.return_value.filter.assert_called_once_with(pk=7)
        self.assertFalse(muted['feedback']['notification_enabled'])
        self.assertEqual(muted['data'], payload['data'])
        self.assertEqual(payload, before)
        with patch('src.apps.system.services.websocket.subscriptions.UserQuerySelector.user') as query:
            query.return_value.only.return_value.filter.return_value.first.return_value = self.user()
            self.assertTrue(WebNotificationSubscriptions.apply(payload, 8)['feedback']['notification_enabled'])

    def test_actuator_default_progress_and_connection_cannot_be_muted_or_forge_topics(self):
        for name in ('u_test_case', 'u_page_steps', 't_set_actuator_config_save_result', ''):
            payload = WebFeedbackService.decorate({'code': 200, 'msg': '示例', 'data': {'func_name': name},
                                                   'feedback': {'subscription_key': 'task_result'}}, 7,
                                                  actuator_origin=True, subscription_key='task_result')
            self.assertEqual(payload['feedback']['subscription_key'], 'executor_default')
            with patch('src.apps.system.services.websocket.subscriptions.UserQuerySelector.user') as query:
                self.assertEqual(WebNotificationSubscriptions.apply(payload, 7), payload)
                query.assert_not_called()
        presence = WebFeedbackService.decorate({'code': 200}, 7, connection_state='online', subscription_key='task_result')
        self.assertEqual(presence['feedback']['subscription_key'], 'required')

    async def test_always_received_topics_skip_subscription_lookup(self):
        for options, topic in (({'actuator_origin': True}, 'executor_default'), ({}, 'required')):
            payload = WebFeedbackService.decorate({'code': 200, 'msg': '示例'}, 7, **options)
            self.assertEqual(payload['feedback']['subscription_key'], topic)
            with patch.object(WebNotificationSubscriptions, 'apply') as apply:
                self.assertEqual(await WebNotificationSubscriptions.resolve(payload, 7), payload)
                apply.assert_not_called()

    def test_server_confirmed_task_results_have_the_registered_topic(self):
        payload = WebFeedbackService.decorate({'code': 200, 'data': {'func_name': 'executor_task_result',
                                              'func_args': {'task_id': 1, 'status': 'success'}}}, 7)
        self.assertEqual(payload['feedback']['subscription_key'], 'task_result')
        self.assertIn('task_result', NotificationCatalog.configurable_keys())

    def test_topic_is_carried_as_server_channel_metadata_not_actuator_payload(self):
        from mangotools.contracts import SocketEnvelopeContract
        from src.apps.system.enums import ClientTypeEnum
        from src.apps.system.services.websocket.message_service import SocketMessageService
        channel = SimpleNamespace(group_send=AsyncMock())
        with patch('src.apps.system.services.websocket.message_service.get_channel_layer', return_value=channel), \
                patch('src.apps.system.services.websocket.message_service.User.objects') as users:
            users.filter.return_value.values_list.return_value.first.return_value = 7
            SocketMessageService.send_socket_data(SocketEnvelopeContract(code=200, msg='完成',
                user='fixture', is_notice=ClientTypeEnum.WEB.value), notification_topic='report_result')
        group, event = channel.group_send.await_args.args
        self.assertEqual(group, 'mango.realtime.user.1.7')
        self.assertEqual(event['subscription_key'], 'report_result')
        self.assertNotIn('subscription_key', event['payload'])

    async def test_preference_read_failure_does_not_drop_business_data(self):
        payload = WebFeedbackService.decorate({'code': 200, 'data': {'saved': True}}, 7, subscription_key='report_result')
        with patch.object(WebNotificationSubscriptions, 'apply', side_effect=RuntimeError('fixture')):
            result = await WebNotificationSubscriptions.resolve(payload, 7)
        self.assertEqual(result['data'], {'saved': True})
        self.assertFalse(result['feedback']['notification_enabled'])

    async def test_channel_delivery_filters_notifications_but_actuator_relay_remains_unchanged(self):
        from src.apps.system.enums import ClientTypeEnum
        from src.processes.realtime.consumer import RealtimeConsumer
        consumer = RealtimeConsumer(registry=MagicMock(), service_instance='fixture')
        consumer.client_type = ClientTypeEnum.WEB.value
        consumer.user_id = 7
        consumer.send_json = AsyncMock()
        with patch.object(WebNotificationSubscriptions, 'apply', wraps=lambda payload, _: {
                **payload, 'feedback': {**payload['feedback'], 'notification_enabled': False}}):
            await consumer.socket_notification({'payload': {'code': 200, 'data': {'original': True}},
                                                'subscription_key': 'report_result'})
        sent = consumer.send_json.await_args.args[0]
        self.assertFalse(sent['feedback']['notification_enabled'])
        self.assertEqual(sent['data'], {'original': True})
