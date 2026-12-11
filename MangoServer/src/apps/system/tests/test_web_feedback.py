from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate

from src.apps.system.api.views.web_feedback import WebFeedbackViews
from src.apps.system.enums import ClientTypeEnum
from mangotools.enums import NotificationLevelEnum, TaskEnum
from src.apps.system.enums.web_feedback import WebFeedbackKind
from src.apps.system.enums.executor import ExecutorTaskStatusEnum, ExecutorTaskTypeEnum
from src.apps.system.services.websocket.feedback_policy import WebFeedbackPolicy
from src.apps.system.services.catalog.enum_catalog import EnumCatalogService
from src.apps.system.services.websocket.web_feedback import WebFeedbackService as Feedback
from src.apps.system.schemas.web_feedback import WebFeedbackEvent
from src.apps.task_center.selectors.web_feedback import WebFeedbackTaskSelector
from src.apps.user.services.authorization.endpoint_permission import EndpointPermissionService
from src.apps.user.services.authorization.permission import PermissionMenuService
from src.processes.realtime.consumer import RealtimeConsumer


class WebFeedbackTests(SimpleTestCase):
    def test_report_levels_follow_execution_status_not_truthiness(self):
        self.assertEqual(WebFeedbackPolicy.execution_level(TaskEnum.WARNING.value), NotificationLevelEnum.WARNING)
        self.assertEqual(WebFeedbackPolicy.execution_level(TaskEnum.SUCCESS.value), NotificationLevelEnum.SUCCESS)
        self.assertEqual(WebFeedbackPolicy.execution_level(TaskEnum.FAIL.value), NotificationLevelEnum.ERROR)

    def test_explicit_notification_level_does_not_derive_color_from_code(self):
        for level in NotificationLevelEnum:
            for code in (200, 300):
                event = Feedback.build({'code': code, 'level': level.value, 'msg': '示例'}, 7, actuator_origin=True)
                self.assertEqual(event.level, level)

    def test_reported_level_cannot_promote_unconfirmed_or_failed_task_results(self):
        legacy = Feedback.build({**self.packet('u_test_case'), 'level': 'success'}, 7, actuator_origin=True)
        self.assertEqual(legacy.level, NotificationLevelEnum.INFO)
        failed = Feedback.build({**self.packet(status='failed'), 'level': 'success'}, 7)
        self.assertEqual(failed.level, NotificationLevelEnum.ERROR)

    def test_every_registered_kind_and_terminal_status_has_an_explicit_level(self):
        self.assertEqual(set(WebFeedbackPolicy.DEFAULT_LEVELS), set(WebFeedbackKind.values))
        self.assertEqual(set(WebFeedbackPolicy.TASK_LEVELS), ExecutorTaskStatusEnum.terminal_values())
        for status, level in {'success': 'success', 'failed': 'error', 'timeout': 'error',
                              'interrupted': 'error', 'cancelled': 'warning'}.items():
            with self.subTest(status=status):
                event = Feedback.build(self.packet(status=status), 7)
                self.assertEqual(event.level, level)
                if status == 'cancelled':
                    self.assertIn('已取消', event.summary)
                    self.assertNotIn('已保存', event.summary)

    def test_connection_and_unconfirmed_results_have_distinct_severity(self):
        self.assertEqual(Feedback.build(self.packet(), 7, connection_state='online').level, NotificationLevelEnum.SUCCESS)
        self.assertEqual(Feedback.build(self.packet(), 7, connection_state='offline').level, NotificationLevelEnum.WARNING)
        self.assertEqual(Feedback.build({**self.packet('u_test_case'), 'code': 300}, 7, actuator_origin=True).level,
                         NotificationLevelEnum.WARNING)
        self.assertEqual(Feedback.build(self.packet('u_test_case'), 7, actuator_origin=True).level, NotificationLevelEnum.INFO)

    def packet(self, name='executor_task_result', **args):
        return {'message_id': 'packet-1', 'code': 200, 'msg': 'result', 'data': {'func_name': name,
            'func_args': {'task_id': 18, 'success': True, 'status': 'success', 'finished_at': '2026-11-27 10:00:00', **args}}}

    def test_confirmed_result_has_stable_identity_and_does_not_mutate_old_packet(self):
        first = self.packet(result_name='示例任务', business_id=4, duration_seconds=8)
        copy = dict(first)
        one = Feedback.decorate(first, 7)
        two = Feedback.decorate({**first, 'message_id': 'different-packet'}, 7)
        self.assertEqual(one['feedback']['event_id'], two['feedback']['event_id'])
        self.assertEqual(one['feedback']['kind'], 'task.result')
        self.assertEqual(one['feedback']['recipient_id'], '7')
        self.assertEqual(one['feedback']['business_id'], '4')
        self.assertEqual(one['data'], first['data'])
        self.assertEqual(copy, first)

    def test_actuator_cannot_forge_a_confirmed_task_result_or_feedback(self):
        packet = {**self.packet(), 'feedback': {'kind': 'task.result', 'recipient_id': '8'}}
        result = Feedback.decorate(packet, 7, actuator_origin=True)
        self.assertEqual(result['feedback']['kind'], 'legacy.result')
        self.assertEqual(result['feedback']['recipient_id'], '7')
        self.assertEqual(result['feedback']['level'], 'info')

    def test_legacy_result_is_not_presented_as_saved_success(self):
        for name in Feedback.LEGACY_RESULTS:
            with self.subTest(name=name):
                event = Feedback.build(self.packet(name), 7, actuator_origin=True)
                self.assertEqual(event.kind, 'legacy.result')
                self.assertEqual(event.status, 'received')
                self.assertNotIn('通过', event.summary)

    def test_progress_and_config_events_stay_silent(self):
        for name in Feedback.PROGRESS_EVENTS | Feedback.CONFIG_EVENTS:
            with self.subTest(name=name):
                self.assertEqual(Feedback.build(self.packet(name), 7, actuator_origin=True).kind, 'operation.progress')

    def test_feedback_does_not_contain_credentials_raw_results_or_exception_text(self):
        packet = self.packet(result_name='password=example-secret', error_message='Traceback secret',
                             result={'cookie': 'example-cookie'})
        event = Feedback.build(packet, 7)
        text = event.model_dump_json()
        self.assertNotIn('example-secret', text)
        self.assertNotIn('example-cookie', text)
        self.assertNotIn('Traceback', text)

    def test_adapter_failure_preserves_old_packet(self):
        packet = self.packet()
        with patch.object(Feedback, 'build', side_effect=RuntimeError('adapter unavailable')):
            self.assertEqual(Feedback.decorate(packet, 7), packet)

    def test_schema_and_frontend_enum_catalog_are_explicit(self):
        data = Feedback.build(self.packet(), 7).model_dump(mode='json')
        self.assertEqual(WebFeedbackEvent.model_validate(data).recipient_id, '7')
        with patch('src.apps.system.services.configuration.system_config.SystemConfigService.get_environment_display_names', return_value={}):
            self.assertIn({'value': 'task.result', 'label': '已确认任务结果'}, EnumCatalogService.catalog()['web_feedback_kind'])

    def test_active_selector_limits_owner_and_excludes_heavy_result_fields(self):
        with patch('src.apps.task_center.selectors.web_feedback.TaskCenterQuerySelector.executor_tasks') as tasks:
            tasks.return_value.filter.return_value.exclude.return_value.order_by.return_value.values.return_value.__getitem__.return_value = []
            WebFeedbackTaskSelector.active(7)
        tasks.return_value.filter.assert_called_once_with(created_by_id=7)
        values = tasks.return_value.filter.return_value.exclude.return_value.order_by.return_value.values
        self.assertNotIn('payload', values.call_args.args)
        self.assertNotIn('result_data', values.call_args.args)
        name = values.call_args.kwargs['display_name']
        self.assertEqual(name.key_name, 'name')
        self.assertEqual(name.lhs.key_name, 'func_args')
        values.return_value.__getitem__.assert_called_once_with(slice(None, 101, None))

    def test_active_http_is_fixed_login_only_and_does_not_accept_another_owner(self):
        for logged_in in (False, True):
            request = APIRequestFactory().get('/api/system/feedback/active', {'user_id': 8})
            if logged_in:
                force_authenticate(request, user=SimpleNamespace(user_obj=SimpleNamespace(id=7)))
            with (patch.object(PermissionMenuService, 'is_effective_super_admin', return_value=False),
                  patch.object(EndpointPermissionService, 'for_user', side_effect=AssertionError('no role lookup')),
                  patch.object(WebFeedbackTaskSelector, 'active', return_value=[]) as active):
                response = WebFeedbackViews.as_view({'get': 'active'})(request)
            if logged_in:
                self.assertEqual(response.data['code'], 200)
                active.assert_called_once_with(7)
                self.assertEqual(response['Cache-Control'], 'no-store')
            else:
                active.assert_not_called()
                self.assertTrue(response.status_code in (401, 403) or response.data.get('code') != 200)

    def test_snapshot_contains_metadata_only_and_preserves_large_ids_as_strings(self):
        event = Feedback.active_task({'id': 9007199254740993, 'update_time': timezone.now(), 'task_type': 'ui_case',
            'status': 'running', 'business_type': 'u_case', 'business_id': 8}, 7)
        self.assertEqual(event.task_id, '9007199254740993')
        self.assertEqual(event.kind, 'task.progress')

    def test_active_task_uses_business_name_not_id_and_handles_missing_names(self):
        row = {'id': 12345, 'update_time': timezone.now(), 'task_type': 'ui_case',
               'status': 'running', 'business_type': 'u_case', 'business_id': 8}
        event = Feedback.active_task({**row, 'display_name': '  示例用例  ', 'task_name': '批次任务'}, 7)
        self.assertEqual(event.title, '示例用例')
        self.assertEqual(event.task_name, '批次任务')
        self.assertEqual(event.task_type_label, 'UI用例')
        self.assertNotIn('12345', event.title)
        self.assertEqual(event.task_id, '12345')
        for name in (None, '', '   ', {}, []):
            self.assertEqual(Feedback.active_task({**row, 'display_name': name}, 7).title, 'UI用例')
        self.assertNotIn('secret-value', Feedback.active_task({**row, 'display_name': 'password=secret-value'}, 7).title)
        self.assertNotIn('secret-value', Feedback.active_task({**row, 'task_name': 'token=secret-value'}, 7).task_name)

    def test_active_task_names_are_loaded_in_one_owner_scoped_report_query(self):
        suite_id = 9007199254740993
        rows = [
            {'id': 1, 'suite_id': suite_id, 'display_name': '用例一'},
            {'id': 2, 'suite_id': str(suite_id), 'display_name': '用例二'},
            {'id': 3, 'suite_id': 12, 'display_name': '用例三'},
            {'id': 4, 'suite_id': 25, 'display_name': '无权关联'},
            {'id': 5, 'suite_id': True, 'display_name': '独立用例'},
        ]
        with patch('src.apps.task_center.selectors.web_feedback.TestCenterQuerySelector.test_suite') as suites:
            suites.return_value.filter.return_value.values_list.return_value = [
                (suite_id, '批次执行名称', '计划名称'),
                (12, '  ', '定时任务名称'),
            ]
            result = WebFeedbackTaskSelector.with_task_names(rows, 7)
        suites.assert_called_once_with()
        suites.return_value.filter.assert_called_once_with(user_id=7, id__in={suite_id, 12, 25})
        self.assertEqual([row['task_name'] for row in result],
                         ['批次执行名称', '批次执行名称', '定时任务名称', '', ''])
        self.assertEqual(result[0]['display_name'], '用例一')

    def test_active_names_use_snapshot_or_batch_business_record_without_n_plus_one(self):
        rows = [{'id': 1, 'task_type': 'ui_case', 'business_type': 'u_case', 'business_id': 10},
                {'id': 2, 'task_type': 'ui_case', 'business_type': 'u_case', 'business_id': 10},
                {'id': 3, 'task_type': 'ui_case', 'business_type': 'u_case', 'business_id': 11, 'root_name': '历史名称'},
                {'id': 4, 'task_type': 'perf_execution', 'business_type': 'perf_run_node', 'business_id': 12,
                 'scenario_name': '性能场景名称'}]
        with patch('src.apps.task_center.selectors.web_feedback.UiQuerySelector.ui_case') as query:
            query.return_value.filter.return_value.values_list.return_value = [(10, '关联用例名称')]
            result = WebFeedbackTaskSelector.with_names(rows)
        query.assert_called_once_with()
        query.return_value.filter.assert_called_once_with(id__in={10})
        self.assertEqual([row['display_name'] for row in result],
                         ['关联用例名称', '关联用例名称', '历史名称', '性能场景名称'])

    def test_active_name_sources_have_real_model_fields_and_all_task_types_have_labels(self):
        from src.apps.system.enums import ServerApiCommandEnum
        for kind in ExecutorTaskTypeEnum:
            self.assertNotEqual(WebFeedbackPolicy.task_label(kind.value), '后台任务')
            for business in (ServerApiCommandEnum.API_INFO.value, ServerApiCommandEnum.API_CASE.value):
                source = WebFeedbackTaskSelector.name_source({'task_type': kind.value, 'business_type': business})
                if source:
                    query, field = source
                    model = query().model
                    for part in field.split('__'):
                        actual = model._meta.get_field(part)
                        model = actual.related_model if actual.is_relation else model

    async def test_relay_keeps_original_result_callback_and_labels_unconfirmed_feedback(self):
        web = SimpleNamespace(consumer=SimpleNamespace(send_json=AsyncMock()))
        consumer = RealtimeConsumer(registry=Mock(touch=AsyncMock(), get_web_connections=AsyncMock(return_value=[web])),
                                    service_instance='example')
        consumer.connection_id = 'example-connection'
        consumer.client_type = ClientTypeEnum.ACTUATOR.value
        consumer._resolve_user_id = AsyncMock(return_value=7)
        consumer.reflection = Mock()
        await consumer.receive_json({**self.packet('u_test_case'), 'is_notice': ClientTypeEnum.WEB.value})
        consumer.reflection.server_data_received.send.assert_called_once()
        payload = web.consumer.send_json.await_args.args[0]
        self.assertEqual(payload['feedback']['kind'], 'legacy.result')
        self.assertEqual(payload['data']['func_name'], 'u_test_case')

    async def test_server_notification_is_bound_to_authenticated_web_recipient(self):
        consumer = RealtimeConsumer(registry=Mock(), service_instance='example')
        consumer.client_type = ClientTypeEnum.WEB.value
        consumer.user_id = 7
        consumer.send_json = AsyncMock()
        with patch('src.apps.system.services.websocket.subscriptions.UserQuerySelector.user') as users:
            users.return_value.only.return_value.filter.return_value.first.return_value = SimpleNamespace(config=[])
            await consumer.socket_notification({'payload': self.packet()})
        self.assertEqual(consumer.send_json.await_args.args[0]['feedback']['recipient_id'], '7')
