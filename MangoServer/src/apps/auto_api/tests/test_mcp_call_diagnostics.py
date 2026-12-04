import asyncio
import time
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from django.test import SimpleTestCase
from exceptiongroup import ExceptionGroup
from mcp.shared.exceptions import McpError
from mcp.types import ErrorData

from src.apps.auto_api.exceptions import API_TARGET_CONNECTION_FAILED, MCP_API_FAILED, McpRuntimeCallError
from src.apps.auto_api.schemas.execution import ApiExecutionRequest
from src.apps.auto_api.services.protocols.mcp import McpProtocolClient
from src.apps.auto_api.services.protocols.mcp_client import ExternalMcpClient
from src.apps.auto_api.services.protocols.mcp_diagnostics import mcp_call_error, safe_mcp_endpoint
from src.apps.auto_api.services.protocols.mcp_session import McpSessionManager
from src.interfaces.mcp.tools.api.api_info import register_api_info_tools


URL = 'https://user:password@example.com/mcp-servers/path-secret?token=query-secret#fragment-secret'
SAFE_URL = 'https://example.com/mcp-servers/[redacted]'


class McpCallDiagnosticsTests(SimpleTestCase):
    def http_error(self):
        request = httpx.Request('POST', URL)
        return httpx.HTTPStatusError('raw-body-secret', request=request,
                                     response=httpx.Response(403, request=request))

    def test_grouped_http_and_connection_failures_keep_codes_without_content(self):
        connection = httpx.ConnectError('connection-secret')
        connection.__cause__ = ConnectionRefusedError(111, 'socket-secret')
        group = ExceptionGroup('wrapper-secret', [
            ExceptionGroup('nested-secret', [self.http_error()]), connection,
        ])
        failure = mcp_call_error(group, stage='initialize', server_url=URL)
        self.assertEqual(failure.code, MCP_API_FAILED.code)
        self.assertEqual(failure.details, {
            'stage': 'initialize', 'target_url': SAFE_URL, 'causes': [
                {'exception_type': 'HTTPStatusError', 'http_status': 403},
                {'exception_type': 'ConnectError'},
                {'exception_type': 'ConnectionRefusedError', 'errno': 111},
            ],
        })
        self.assertIn('HTTP 403', failure.msg)
        self.assertNotIn('secret', failure.msg)
        self.assertNotIn('password', failure.msg)
        self.assertEqual(safe_mcp_endpoint('relative/path?key=secret'), '未知地址')

    def test_direct_network_error_preserves_existing_code(self):
        failure = mcp_call_error(ConnectionResetError(104, 'raw-secret'), stage='transport', server_url=URL)
        self.assertEqual(failure.code, API_TARGET_CONNECTION_FAILED.code)
        self.assertEqual(failure.details['causes'], [{'exception_type': 'ConnectionResetError', 'errno': 104}])
        self.assertNotIn('raw-secret', failure.msg)

    def test_runtime_identifies_initialization_and_tool_call_stage(self):
        @asynccontextmanager
        async def transport(**_kwargs):
            yield None, None, None

        for stage in ('initialize', 'tool_call'):
            with self.subTest(stage=stage):
                client = SimpleNamespace(initialize=AsyncMock(return_value={}), call_tool=AsyncMock())
                context = MagicMock()
                context.__aenter__.return_value = client
                if stage == 'initialize':
                    client.initialize.side_effect = ExceptionGroup('TaskGroup', [self.http_error()])
                    expected = {'exception_type': 'HTTPStatusError', 'http_status': 403}
                else:
                    client.call_tool.side_effect = McpError(ErrorData(code=-32603, message='rpc-secret'))
                    expected = {'exception_type': 'McpError', 'rpc_code': -32603}
                with patch.object(ExternalMcpClient, 'runtime_transport_context', transport), \
                        patch('src.apps.auto_api.services.protocols.mcp_client.ClientSession', return_value=context), \
                        self.assertRaises(McpRuntimeCallError) as caught:
                    asyncio.run(ExternalMcpClient._call_tool_runtime(
                        server_url=URL, transport_type=0, headers={}, tool_name='example', arguments={},
                        timeout_seconds=10,
                    ))
                self.assertEqual(caught.exception.details['stage'], stage)
                self.assertEqual(caught.exception.details['causes'], [expected])
                if stage == 'initialize':
                    client.call_tool.assert_not_awaited()

    def test_protocol_logs_and_tool_response_expose_only_safe_diagnostics(self):
        failure = mcp_call_error(self.http_error(), stage='initialize', server_url=URL)
        request = ApiExecutionRequest(method='MCP_CALL', url=URL, protocol_type='mcp',
                                      headers={'Authorization': 'header-secret'}, mcp_tool_name='example')
        with patch.object(ExternalMcpClient, 'call_tool_runtime', side_effect=failure), \
                self.assertLogs('api', level='ERROR') as logs, self.assertRaises(McpRuntimeCallError):
            McpProtocolClient(timeout=10, api_info_id=42).request(
                request, SimpleNamespace(request_body={'key': 'body-secret'}), time.time(),
            )
        self.assertIn('api_info_id=42', logs.output[0])
        self.assertIn(SAFE_URL, logs.output[0])
        self.assertNotIn('secret', logs.output[0])

        tools = {}
        def register(func):
            tools[func.__name__] = func
            return func

        register_api_info_tools(SimpleNamespace(tool=lambda: register))
        module = 'src.interfaces.mcp.tools.api.api_info'
        with patch(f'{module}.current_user', return_value=SimpleNamespace(id=1)), \
                patch(f'{module}._selected_env', return_value=0), \
                patch(f'{module}.TestApiInfo') as runner, \
                patch(f'{module}.ExecutionResultService.save_result') as save_result:
            runner.return_value.api_info_run.side_effect = failure
            result = tools['run_api_info'](42)
        save_result.assert_not_called()
        self.assertFalse(result['success'])
        self.assertEqual(result['error_code'], 'API_INFO_RUN_FAILED')
        self.assertEqual(result['details'], {'code': MCP_API_FAILED.code, **failure.details})
        self.assertNotIn('secret', str(result))

    def test_case_session_trace_records_sanitized_initialization_failure(self):
        manager = McpSessionManager.__new__(McpSessionManager)
        manager.trace_recorder = MagicMock()
        manager._sessions = {}
        manager._run = asyncio.run
        manager._ensure_session = AsyncMock(side_effect=ExceptionGroup('TaskGroup', [self.http_error()]))
        with self.assertRaises(McpRuntimeCallError) as caught:
            manager.call_tool(server_url=URL, transport_type=0, headers={'Authorization': 'header-secret'},
                              tool_name='example', arguments={}, timeout_seconds=10)
        self.assertEqual(caught.exception.details['stage'], 'initialize')
        self.assertEqual(manager.trace_recorder.start_step.call_args.args[2]['server_url'], SAFE_URL)
        message = manager.trace_recorder.fail_step.call_args.args[1]
        self.assertIn('HTTP 403', message)
        self.assertNotIn('secret', message)
