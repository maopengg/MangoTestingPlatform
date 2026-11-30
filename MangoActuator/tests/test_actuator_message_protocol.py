import asyncio
import json
import inspect
from collections import deque
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

from mangotools.contracts import SocketEnvelopeContract
from mangotools.enums import (ActuatorApiEventEnum, ActuatorPytestEventEnum, ActuatorToolsEventEnum,
                             ActuatorUiEventEnum, ClientTypeEnum, NotificationLevelEnum, TaskEnum)

from src.network.web_socket.websocket_client import ConnectionState, WebSocketClient
from src.network.http.apis.actuator_tasks import ActuatorTaskApi
from src.network.http.apis.base import ApiError
from src.network.http.apis.system import SystemApi
from src.enums.tools_enum import MessageEnum
from src.tools.send_global_msg import send_global_msg
from src.services.notifications.policy import normalize_notification_level, execution_notification_level


class ActuatorNotificationLevelTests(TestCase):
    def test_local_messages_and_legacy_tips_normalize_to_shared_enum(self):
        for level in NotificationLevelEnum:
            with patch('src.tools.send_global_msg.global_msg_queue') as queue:
                send_global_msg('失败/成功只是正文，不能决定颜色', level=level)
            self.assertIs(queue.put.call_args.args[0].level, level)
        self.assertIs(normalize_notification_level(3), NotificationLevelEnum.WARNING)
        self.assertIs(normalize_notification_level(0), NotificationLevelEnum.ERROR)
        from src.tk_pages.pages.logs import _level_name
        self.assertEqual(_level_name(NotificationLevelEnum.INFO, '失败'), 'info')
        self.assertEqual(_level_name(NotificationLevelEnum.ERROR, '成功'), 'error')

    def test_execution_states_have_explicit_notification_levels(self):
        expected = {TaskEnum.FAIL: 'error', TaskEnum.SUCCESS: 'success', TaskEnum.WARNING: 'warning',
                    TaskEnum.STOPPED: 'warning', TaskEnum.INFRASTRUCTURE_BLOCKED: 'warning',
                    TaskEnum.PROCEED: 'info', TaskEnum.STAY_BEGIN: 'info'}
        for state, level in expected.items():
            self.assertEqual(execution_notification_level(state).value, level)

    def test_desktop_status_color_uses_shared_level_not_message_text(self):
        from src.tk_pages.application import TkActuatorApplication
        from src.tk_pages.theme import COLORS
        app = SimpleNamespace(status_var=Mock(), status_dot=Mock())
        for level, tone in ((NotificationLevelEnum.INFO, 'primary'), (NotificationLevelEnum.SUCCESS, 'success'),
                            (NotificationLevelEnum.WARNING, 'warning'), (NotificationLevelEnum.ERROR, 'danger')):
            TkActuatorApplication.set_status(app, '正文不决定颜色', level)
            app.status_dot.configure.assert_called_with(foreground=COLORS[tone])


class ActuatorHttpMessageTests(IsolatedAsyncioTestCase):
    CASES = {
        'pull': (('message-1', 'ui', 1, 0, 10), {}, 'actuator/tasks/pull'),
        'pytest_git_credentials': (('example-ref', 12, 'dispatch-1'), {}, 'actuator/tasks/pytest-git-credentials'),
        'ack': (('message-1', []), {}, 'actuator/tasks/ack'),
        'claim': ((), {'connection_id': 'connection-1'}, 'actuator/tasks/claim'),
        'draining': ((True,), {'connection_id': 'connection-1'}, 'actuator/tasks/draining'),
        'running': ((12,), {'connection_id': 'connection-1'}, 'actuator/tasks/12/running'),
        'heartbeat': ((12,), {'connection_id': 'connection-1'}, 'actuator/tasks/12/heartbeat'),
        'progress': ((12, {'current': 1, 'total': 2}), {'connection_id': 'connection-1'}, 'actuator/tasks/12/progress'),
        'result': ((12, True), {'connection_id': 'connection-1', 'attempt': 2, 'result_data': {'status': 1}}, 'actuator/tasks/12/result'),
        'report_system_error': (('example:test', 'RuntimeError', '示例异常'), {}, 'actuator/tasks/system-errors'),
    }

    def test_all_task_api_message_methods_are_covered(self):
        methods = {name for name, method in ActuatorTaskApi.__dict__.items()
                   if not name.startswith('_') and inspect.iscoroutinefunction(method)}
        self.assertEqual(methods, set(self.CASES))

    async def test_every_http_message_preserves_route_and_rejects_business_errors(self):
        for name, (args, kwargs, route) in self.CASES.items():
            for code in (200, 403):
                with self.subTest(name=name, code=code):
                    client = SimpleNamespace(post=AsyncMock(return_value={'code': code, 'msg': '示例响应', 'data': {}}))
                    auth = Mock(get_headers=Mock(return_value={'Source-Type': str(ClientTypeEnum.ACTUATOR.value)}))
                    api = ActuatorTaskApi(client, auth)
                    if code == 200:
                        self.assertEqual((await getattr(api, name)(*args, **kwargs))['code'], 200)
                    else:
                        with self.assertRaises(ApiError):
                            await getattr(api, name)(*args, **kwargs)
                    self.assertEqual(client.post.await_args.args[0], route)
                    self.assertEqual(client.post.await_args.kwargs['headers'], auth.get_headers.return_value)
                    body = client.post.await_args.kwargs['json']
                    if 'connection_id' in kwargs:
                        self.assertEqual(body['connection_id'], 'connection-1')
                    if name == 'result':
                        self.assertEqual(body['attempt'], 2)
                        self.assertEqual(body['result_data'], {'status': 1})

    async def test_login_acceptance_reinitializes_client_but_rejection_does_not(self):
        module = 'src.network.http.apis.system'
        for accepted in (True, False):
            client = SimpleNamespace(raw_request=AsyncMock(return_value={
                'code': 200 if accepted else 300, 'msg': '示例登录',
                'data': {'token': 'example-token'} if accepted else None}))
            auth = Mock()
            api = SystemApi(client, auth)
            with (patch.object(api, '_auth_base_urls', return_value=['https://example.com/api/']),
                  patch('src.network.http.set_api_base_url') as set_url,
                  patch('src.network.http.reinit_client') as reinit,
                  patch(module + '.ActuatorSystemErrorReporter.report', new=AsyncMock())):
                response = await api.login('example-user', 'example-password')
            self.assertEqual(response.code, 200 if accepted else 300)
            self.assertEqual(auth.set_token.call_count, 1 if accepted else 0)
            self.assertEqual(reinit.call_count, 1 if accepted else 0)
            self.assertEqual(set_url.call_count, 1 if accepted else 0)
            request = client.raw_request.await_args.kwargs['data']
            self.assertEqual(request['type'], ClientTypeEnum.ACTUATOR.value)
            self.assertNotEqual(request['password'], 'example-password')


class ActuatorMessageSerializationTests(TestCase):
    def test_local_feedback_types_only_use_local_queue(self):
        for kind in MessageEnum:
            with (patch('src.tools.send_global_msg.global_msg_queue') as queue,
                  patch('src.tools.send_global_msg._write_realtime_log') as write):
                send_global_msg('示例本地反馈', kind)
            queue.put.assert_called_once()
            self.assertEqual(queue.put.call_args.args[0].type, kind)
            self.assertEqual(write.call_count, 1 if kind == MessageEnum.REAL_TIME else 0)

    def test_every_shared_event_roundtrips_through_actual_sender_serializer(self):
        for enum in (ActuatorApiEventEnum, ActuatorToolsEventEnum, ActuatorUiEventEnum, ActuatorPytestEventEnum):
            for event in enum:
                for code in (200, 300):
                    with self.subTest(event=event.value, code=code):
                        raw = WebSocketClient._build_socket_json('示例消息', code, event.value,
                            {'id': 12, 'nested': {'rows': [1, 2]}}, ClientTypeEnum.WEB,
                            'initiator-user', 'message-1')
                        packet = SocketEnvelopeContract.model_validate_json(raw)
                        self.assertEqual(packet.message_id, 'message-1')
                        self.assertEqual(packet.user, 'initiator-user')
                        self.assertEqual(packet.code, code)
                        self.assertEqual(packet.data.func_name, event.value)
                        self.assertEqual(packet.data.func_args, {'id': 12, 'nested': {'rows': [1, 2]}})


class ActuatorMessageTransportTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.state = WebSocketClient._connection_state
        self.queue = WebSocketClient._message_queue
        self.running = WebSocketClient.running
        WebSocketClient._connection_state = ConnectionState.AUTHENTICATED
        WebSocketClient._message_queue = deque(maxlen=1000)
        self.debug = patch('src.network.web_socket.websocket_client.settings.IS_DEBUG', False)
        self.report = patch('src.network.web_socket.websocket_client.ActuatorSystemErrorReporter.report', new=AsyncMock())
        self.debug.start(); self.report.start()

    async def asyncTearDown(self):
        WebSocketClient._connection_state = self.state
        WebSocketClient._message_queue = self.queue
        WebSocketClient.running = self.running
        self.debug.stop(); self.report.stop()

    async def test_authenticated_send_preserves_identity_and_arguments(self):
        with patch.object(WebSocketClient, '_send_direct', new=AsyncMock()) as send:
            await WebSocketClient.async_send('示例消息', func_name='u_test_case', func_args={'id': 12},
                is_notice=ClientTypeEnum.WEB, user='initiator-user', message_id='message-1')
        send.assert_awaited_once()
        self.assertEqual(send.await_args.kwargs['message_id'], 'message-1')
        self.assertEqual(send.await_args.kwargs['func_args'], {'id': 12})
        self.assertEqual(send.await_args.kwargs['user'], 'initiator-user')
        self.assertFalse(WebSocketClient._message_queue)

    async def test_explicit_level_is_serialized_independently_of_code(self):
        for level in NotificationLevelEnum:
            for code in (200, 300):
                with patch.object(WebSocketClient, '_send_json_direct', new=AsyncMock()) as send:
                    await WebSocketClient.async_send('示例反馈', code=code, level=level, user='initiator-user')
                payload = json.loads(send.await_args.args[0])
                self.assertEqual(payload['level'], level.value)
                self.assertEqual(payload['code'], code)

    async def test_ui_and_pytest_result_senders_use_state_level_not_truthiness(self):
        from src.services.ui.test_case import TestCase as UiCase
        from src.services.pytest.test_case import TestCase as PytestCase
        for case_type, module in ((UiCase, 'ui'), (PytestCase, 'pytest')):
            for state in (TaskEnum.SUCCESS.value, TaskEnum.WARNING.value, TaskEnum.FAIL.value):
                case = case_type.__new__(case_type)
                case.case_model = SimpleNamespace(name='示例用例', test_suite_details=None, test_suite_id=None,
                                                 send_user='initiator-user')
                case.case_result = SimpleNamespace(status=state)
                path = f'src.services.{module}.test_case'
                with (patch(path + '.socket_conn.async_send', new=AsyncMock()) as send,
                      patch(path + '.send_global_msg'),
                      patch('src.tools.executor_task_context.is_executor_task', return_value=False)):
                    if module == 'ui':
                        await case.send_case_result('示例结果')
                    else:
                        await case.send_case_result()
                self.assertEqual(send.await_args.kwargs['level'], execution_notification_level(state))
                if state == TaskEnum.WARNING.value:
                    self.assertEqual(send.await_args.kwargs['code'], 200)
                    self.assertEqual(send.await_args.kwargs['level'], NotificationLevelEnum.WARNING)

    async def test_offline_and_failed_send_keep_original_message_for_retry(self):
        for connected in (False, True):
            WebSocketClient._message_queue.clear()
            WebSocketClient._connection_state = ConnectionState.AUTHENTICATED if connected else ConnectionState.DISCONNECTED
            with patch.object(WebSocketClient, '_send_direct', new=AsyncMock(side_effect=OSError('offline'))) as send:
                await WebSocketClient.async_send('示例消息', user='initiator-user', message_id='message-1')
            self.assertEqual(len(WebSocketClient._message_queue), 1)
            self.assertEqual(WebSocketClient._message_queue[0]['message_id'], 'message-1')
            self.assertEqual(send.await_count, 1 if connected else 0)

    async def test_reliable_send_only_removes_local_record_after_socket_send_succeeds(self):
        module = 'src.network.web_socket.websocket_client.WebSocketReliableQueue'
        for outcome in ('offline', 'sent', 'failed'):
            WebSocketClient._connection_state = ConnectionState.DISCONNECTED if outcome == 'offline' else ConnectionState.AUTHENTICATED
            with (patch(module + '.insert', return_value=19) as insert,
                  patch(module + '.delete') as delete, patch(module + '.mark_failed') as failed,
                  patch.object(WebSocketClient, '_send_json_direct', new=AsyncMock(
                      side_effect=OSError('offline') if outcome == 'failed' else None)) as send):
                await WebSocketClient.async_send('示例结果', func_name='u_test_case', func_args={'id': 12},
                    user='initiator-user', reliable=True, message_id='message-1')
            raw = json.loads(insert.call_args.args[0])
            self.assertEqual(raw['message_id'], 'message-1')
            self.assertEqual(raw['data']['func_name'], 'u_test_case')
            self.assertEqual(delete.call_count, 1 if outcome == 'sent' else 0)
            self.assertEqual(failed.call_count, 1 if outcome == 'failed' else 0)
            self.assertEqual(send.await_count, 0 if outcome == 'offline' else 1)

    async def test_reliable_retry_reuses_same_wire_message(self):
        module = 'src.network.web_socket.websocket_client.WebSocketReliableQueue'
        payload = WebSocketClient._build_socket_json('示例结果', func_name='u_test_case', func_args={'id': 12},
            user='initiator-user', message_id='message-1')
        row = {'id': 19, 'payload': payload, 'retry_count': 1, 'message_type': 'u_test_case'}
        WebSocketClient.running = True
        sleeps = 0

        async def stop_after_two(_seconds):
            nonlocal sleeps
            sleeps += 1
            if sleeps == 2:
                WebSocketClient.running = False

        with (patch(module + '.cleanup_expired'), patch(module + '.list_due', return_value=[row]),
              patch(module + '.delete') as delete, patch(module + '.mark_failed') as failed,
              patch.object(WebSocketClient, '_send_json_direct', new=AsyncMock(side_effect=[OSError('offline'), None])) as send,
              patch('src.network.web_socket.websocket_client.asyncio.sleep', side_effect=stop_after_two)):
            await WebSocketClient._process_reliable_queue()
        self.assertEqual([call.args[0] for call in send.await_args_list], [payload, payload])
        failed.assert_called_once()
        delete.assert_called_once_with(19)

    async def test_memory_queue_retry_keeps_identity_until_send_succeeds(self):
        message = {'msg': '示例反馈', 'user': 'initiator-user', 'message_id': 'message-1'}
        WebSocketClient._message_queue.append(message)
        WebSocketClient.running = True
        sleeps = 0

        async def stop_after_two(_seconds):
            nonlocal sleeps
            sleeps += 1
            if sleeps == 2:
                WebSocketClient.running = False

        with (patch.object(WebSocketClient, '_send_direct', new=AsyncMock(side_effect=[OSError('offline'), None])) as send,
              patch('src.network.web_socket.websocket_client.asyncio.sleep', side_effect=stop_after_two)):
            await WebSocketClient._process_message_queue()
        self.assertEqual([call.kwargs for call in send.await_args_list], [message, message])
        self.assertFalse(WebSocketClient._message_queue)

    async def test_sync_bridge_uses_existing_loop_and_fails_if_not_initialized(self):
        loop = object()

        def scheduled(coroutine, target):
            coroutine.close()
            self.assertIs(target, loop)

        with (patch.object(WebSocketClient, 'parent', SimpleNamespace(loop=loop)),
              patch('src.network.web_socket.websocket_client.asyncio.run_coroutine_threadsafe', side_effect=scheduled) as schedule):
            WebSocketClient.sync_send('示例反馈', user='initiator-user')
        schedule.assert_called_once()
        with patch.object(WebSocketClient, 'parent', None), self.assertRaises(RuntimeError):
            WebSocketClient.sync_send('示例反馈')

    async def test_handshake_only_publishes_presence_after_server_accepts(self):
        module = 'src.network.web_socket.websocket_client'
        for reply in ('accepted', 'rejected', 'timeout'):
            socket = SimpleNamespace(recv=AsyncMock(side_effect=asyncio.TimeoutError() if reply == 'timeout' else None,
                return_value=json.dumps({'code': 200 if reply == 'accepted' else 300, 'msg': '示例握手'})))
            cache = Mock(get_sql_cache=Mock(return_value='executor-user'))
            with (patch.object(WebSocketClient, 'websocket', socket),
                  patch.object(WebSocketClient, '_send_direct', new=AsyncMock()) as send,
                  patch(module + '.SqlCache', return_value=cache), patch(module + '.send_global_msg'),
                  patch(module + '.is_web_live_stream_supported', return_value=False),
                  patch(module + '.asyncio.sleep', new=AsyncMock())):
                result = await WebSocketClient.client_hands()
            self.assertEqual(result, reply == 'accepted')
            self.assertEqual(send.await_count, 2 if result else 1)
            if result:
                self.assertEqual(send.await_args.kwargs['func_name'], ActuatorToolsEventEnum.SET_USERINFO.value)
