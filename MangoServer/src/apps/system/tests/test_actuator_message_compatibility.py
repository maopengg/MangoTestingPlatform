import ast
from pathlib import Path
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from urllib.parse import urlencode

from django.test import SimpleTestCase
from django.utils import timezone
from mangotools.contracts import SocketCommandContract, SocketEnvelopeContract
from mangotools.enums import (ActuatorApiEventEnum, ActuatorPytestEventEnum, ActuatorToolsEventEnum,
                             ActuatorUiEventEnum)

from src.apps.system.enums import ClientTypeEnum, ExecutorTaskStatusEnum
from src.apps.system.services.websocket.consumer import ServerInterfaceReflection
from src.apps.system.services.websocket.consumer.system import SystemConsumer
from src.apps.system.services.websocket.web_feedback import WebFeedbackService
from src.apps.system.services.websocket.message_service import SocketMessageService
from src.apps.system.services.websocket.connection_service import SocketConnectionService
from src.apps.task_center.services.execution.executor_task import ExecutorTaskService
from src.apps.user.services.authentication.password import double_md5, encode_plain_password
from src.processes.realtime.consumer import RealtimeConsumer


# 测试清单独立于生产分流：新增共享枚举或实际发送入口时，覆盖守卫要求显式补测。
SERVER_ONLY = {'a_recording_api', 't_set_userinfo', 't_get_task'}
WEB_CALLBACK = {'t_set_operation_options', 't_set_actuator_config_snapshot', 't_set_actuator_config_save_result',
                'u_live_workspace_status', 'u_page_steps', 'u_test_case', 'u_test_suite_details',
                'p_test_case', 'p_test_suite_details'}
WEB_ONLY = {'u_page_step_node_progress'}
RESERVED = {'t_refresh_method_options', 't_task_available', 't_stop_test_suite'}
EVENT_ENUMS = (ActuatorApiEventEnum, ActuatorToolsEventEnum, ActuatorUiEventEnum, ActuatorPytestEventEnum)


class ActuatorMessageInventoryTests(SimpleTestCase):
    def test_every_shared_event_is_explicitly_active_or_reserved(self):
        values = {event.value for enum in EVENT_ENUMS for event in enum}
        self.assertEqual(values, SERVER_ONLY | WEB_CALLBACK | WEB_ONLY | RESERVED)
        self.assertEqual(RealtimeConsumer.SERVER_CALLBACK_NOTICE_FUNCTIONS, WEB_CALLBACK)
        for name in SERVER_ONLY | WEB_CALLBACK:
            self.assertTrue(callable(getattr(ServerInterfaceReflection(), name, None)), name)

    def test_actual_actuator_enum_references_are_all_covered(self):
        root = Path(__file__).resolve().parents[5] / 'MangoActuator' / 'src'
        enums = {enum.__name__: enum for enum in EVENT_ENUMS}
        used = set()
        for source in root.rglob('*.py'):
            tree = ast.parse(source.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in enums:
                    used.add(enums[node.value.id][node.attr].value)
        self.assertEqual(used, SERVER_ONLY | WEB_CALLBACK | WEB_ONLY)
        self.assertFalse(used & RESERVED)

    def test_reserved_and_unknown_callbacks_do_not_restore_retired_handlers(self):
        reflection = ServerInterfaceReflection()
        for name in sorted(RESERVED | {'example_unknown_event'}):
            with (patch.object(reflection.executor, 'submit') as submit,
                  patch('src.apps.system.services.websocket.consumer.log.system.warning') as warning):
                reflection.data_received_handler('websocket', data=SocketCommandContract(func_name=name, func_args={}))
            submit.assert_not_called()
            warning.assert_called_once()


class ActuatorMessageRoutingTests(SimpleTestCase):
    def make_consumer(self):
        web = SimpleNamespace(consumer=SimpleNamespace(send_json=AsyncMock()))
        registry = Mock(touch=AsyncMock(), get_web_connections=AsyncMock(return_value=[web]))
        consumer = RealtimeConsumer(registry=registry, service_instance='example')
        consumer.connection_id = 'connection-1'
        consumer.client_type = ClientTypeEnum.ACTUATOR.value
        consumer.user_id, consumer.username = 7, 'executor-user'
        consumer._resolve_user_id = AsyncMock(return_value=8)
        consumer.reflection = Mock()
        consumer.send_json, consumer.close = AsyncMock(), AsyncMock()
        return consumer, web

    async def test_every_active_event_preserves_callback_and_wire_fields(self):
        for name in sorted(SERVER_ONLY | WEB_CALLBACK | WEB_ONLY):
            for code in (200, 300):
                with self.subTest(name=name, code=code):
                    consumer, web = self.make_consumer()
                    order = []
                    consumer.reflection.server_data_received.send.side_effect = lambda **_: order.append('callback')
                    web.consumer.send_json.side_effect = lambda _: order.append('relay')
                    args = {'id': 12, 'status': 1, 'sample': {'nested': [1, 2]}}
                    packet = SocketEnvelopeContract(message_id=f'{name}-{code}', code=code, msg='示例反馈',
                        user='initiator-user', is_notice=None if name in SERVER_ONLY else ClientTypeEnum.WEB,
                        data=SocketCommandContract(func_name=name, func_args=args)).model_dump(mode='json')
                    await consumer.receive_json(packet)
                    if name in SERVER_ONLY | WEB_CALLBACK:
                        consumer.reflection.server_data_received.send.assert_called_once()
                        command = consumer.reflection.server_data_received.send.call_args.kwargs['data']
                        self.assertEqual(command.func_name, name)
                        self.assertEqual(command.func_args, args)
                        self.assertEqual(command.message_id, packet['message_id'])
                    else:
                        consumer.reflection.server_data_received.send.assert_not_called()
                    if name in SERVER_ONLY:
                        web.consumer.send_json.assert_not_awaited()
                    else:
                        web.consumer.send_json.assert_awaited_once()
                        sent = web.consumer.send_json.await_args.args[0]
                        self.assertEqual(sent['data']['func_args'], args)
                        self.assertEqual(sent['message_id'], packet['message_id'])
                        self.assertEqual(sent['code'], code)
                        self.assertEqual(sent['user'], 'initiator-user')
                        self.assertEqual(sent['feedback']['recipient_id'], '8')
                        self.assertNotEqual(sent['feedback']['kind'], 'task.result')
                        self.assertNotEqual(sent['feedback']['level'], 'success')
                    expected = (['callback'] if name in SERVER_ONLY | WEB_CALLBACK else []) + (['relay'] if name not in SERVER_ONLY else [])
                    self.assertEqual(order, expected)

    async def test_authenticated_connection_and_disconnect_notify_owner_not_a_broadcast(self):
        consumer, web = self.make_consumer()
        consumer.connection_id = ''
        consumer._verify_user = AsyncMock(return_value=(7, 'executor-user'))
        consumer._client_type = Mock(return_value=ClientTypeEnum.ACTUATOR.value)
        consumer._accept_once = AsyncMock()
        consumer._join_notification_groups = AsyncMock()
        consumer._close_replaced_connection = AsyncMock()
        consumer.registry.register = AsyncMock(return_value=None)
        registration = SimpleNamespace(connection=SimpleNamespace(connection_id='connection-1'))
        with patch.object(SocketConnectionService, 'register', return_value=registration):
            await consumer.connect()
        handshake = consumer.send_json.await_args.args[0]
        self.assertEqual(handshake['connection_id'], 'connection-1')
        self.assertIsNone(handshake['data'])
        event = web.consumer.send_json.await_args.args[0]['feedback']
        self.assertEqual((event['recipient_id'], event['kind'], event['level']), ('7', 'executor.state', 'success'))
        consumer.registry.get_web_connections.assert_awaited_once_with(7)

        async def cleanup():
            consumer.connection_id = ''
            return True

        consumer._cleanup_connection = AsyncMock(side_effect=cleanup)
        await consumer.disconnect(1000)
        event = web.consumer.send_json.await_args.args[0]['feedback']
        self.assertEqual((event['recipient_id'], event['status'], event['level']), ('7', 'offline', 'warning'))

    async def test_rejected_login_never_publishes_connection_notification(self):
        consumer, web = self.make_consumer()
        consumer._verify_user = AsyncMock(return_value=None)
        await consumer.connect()
        consumer.close.assert_awaited_once_with(code=4401)
        web.consumer.send_json.assert_not_awaited()

    @patch("src.processes.realtime.consumer.UserQuerySelector.user")
    def test_websocket_password_authentication_rejects_legacy_hash(self, users):
        password = 'ExistingPasswordForTest1!'
        digest = double_md5(password)
        user = SimpleNamespace(id=7, username='executor-user', password=digest, save=Mock())
        users.return_value.get.return_value = user
        consumer, _ = self.make_consumer()
        consumer.scope = {"query_string": urlencode({"username": user.username, "password": digest}).encode()}
        verify = RealtimeConsumer._verify_user.__wrapped__

        self.assertIsNone(verify(consumer))
        user.password = encode_plain_password(password)
        self.assertEqual(verify(consumer), (user.id, user.username))
        user.save.assert_not_called()

    def test_all_current_completion_task_types_and_terminal_states_have_safe_feedback(self):
        finished = timezone.now()
        for task_type in ExecutorTaskService.COMPLETION_NOTIFICATION_TASK_TYPES:
            for status in ExecutorTaskStatusEnum.terminal_values():
                task = SimpleNamespace(id=18, task_type=task_type, status=status,
                    created_by=SimpleNamespace(username='initiator-user'), result_data={'name': '示例执行'},
                    payload={}, business_type='example', business_id=12, error_message='password=example-secret',
                    started_at=finished - timedelta(seconds=3), finished_at=finished)
                notice = SocketMessageService.build_executor_task_result_notice(task)
                event = WebFeedbackService.build(notice.model_dump(mode='json'), 8)
                self.assertEqual(event.kind, 'task.result')
                self.assertEqual(event.level, 'success' if status == 'success' else 'warning' if status == 'cancelled' else 'error')
                self.assertNotIn('example-secret', event.model_dump_json())

    async def test_heartbeat_and_handshake_are_internal_not_user_notifications(self):
        for msg in ('执行器心跳', '执行器请求连接'):
            consumer, web = self.make_consumer()
            await consumer.receive_json({'code': 200, 'msg': msg})
            consumer.registry.touch.assert_awaited_once_with('connection-1')
            consumer.reflection.server_data_received.send.assert_not_called()
            web.consumer.send_json.assert_not_awaited()

    async def test_untyped_feedback_is_safe_and_does_not_run_business_callback(self):
        for code, level in ((200, 'info'), (300, 'error')):
            consumer, web = self.make_consumer()
            await consumer.receive_json({'code': code, 'msg': 'password=example-secret',
                                         'is_notice': ClientTypeEnum.WEB.value})
            consumer.reflection.server_data_received.send.assert_not_called()
            feedback = web.consumer.send_json.await_args.args[0]['feedback']
            self.assertEqual(feedback['level'], level)
            self.assertNotIn('example-secret', str(feedback))

    async def test_web_cannot_forge_actuator_callback_or_notice(self):
        for name in sorted(SERVER_ONLY | WEB_CALLBACK | WEB_ONLY):
            consumer, web = self.make_consumer()
            consumer.client_type = ClientTypeEnum.WEB.value
            await consumer.receive_json({'code': 200, 'msg': '示例', 'is_notice': ClientTypeEnum.WEB.value,
                                         'data': {'func_name': name, 'func_args': {}}})
            consumer.reflection.server_data_received.send.assert_not_called()
            web.consumer.send_json.assert_not_awaited()
            self.assertEqual(consumer.send_json.await_args.args[0]['code'], 403)

    async def test_missing_registration_and_invalid_envelope_do_not_dispatch(self):
        consumer, _ = self.make_consumer()
        consumer.connection_id = ''
        await consumer.receive_json({'code': 200, 'msg': '示例'})
        consumer.close.assert_awaited_once_with(code=4401)
        consumer.reflection.server_data_received.send.assert_not_called()
        consumer, _ = self.make_consumer()
        await consumer.receive_json({'code': 'invalid', 'msg': '示例'})
        consumer.reflection.server_data_received.send.assert_not_called()
        self.assertEqual(consumer.send_json.await_args.args[0]['code'], 400)

    def test_configuration_callbacks_actually_store_results_not_only_relay(self):
        module = 'src.apps.system.services.websocket.consumer.system'
        with (patch(module + '.CacheDataService.upsert_unique_key') as save,
              patch(module + '.SystemConfigService.invalidate')):
            SystemConsumer.t_set_operation_options.__wrapped__(SystemConsumer, {'version': 'example', 'data': {}})
        save.assert_called_once()
        for name, setter in (('t_set_actuator_config_snapshot', 'set_snapshot'),
                             ('t_set_actuator_config_save_result', 'set_save_result')):
            for status in (True, False):
                with (patch(module + '.ActuatorConfigRuntimeService.' + setter) as save,
                      patch.object(SystemConsumer, '_sync_socket_user_runtime_status')):
                    getattr(SystemConsumer, name).__wrapped__(SystemConsumer, {'request_id': 'request-1', 'status': status})
                self.assertEqual(save.call_args.args[0], 'request-1')
                self.assertEqual(save.call_args.args[1]['status'], 'success' if status else 'failed')

    def test_final_steps_and_config_failures_do_not_claim_false_success(self):
        for code in (200, 300):
            event = WebFeedbackService.build({'code': code, 'data': {'func_name': 'u_page_steps',
                'func_args': {'is_final': True}}}, 7, actuator_origin=True)
            self.assertEqual(event.kind, 'legacy.result')
            self.assertEqual(event.level, 'info' if code == 200 else 'warning')
        for name in ('t_set_actuator_config_snapshot', 't_set_actuator_config_save_result'):
            event = WebFeedbackService.build({'code': 200, 'data': {'func_name': name,
                'func_args': {'status': False, 'message': 'password=example-secret'}}}, 7, actuator_origin=True)
            self.assertEqual(event.level, 'error')
            self.assertEqual(event.status, 'failed')
            self.assertNotIn('已更新', event.title)
            self.assertNotIn('example-secret', event.model_dump_json())
