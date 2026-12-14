"""串联真实 REST、MCP handler、关系化配置及本地 HTTP 执行；只写独立内存库。"""
import json
from datetime import datetime
from functools import wraps
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from asgiref.sync import async_to_sync, sync_to_async
from fastmcp import Client, FastMCP
from fastmcp.server.auth import AccessToken

from django.test import SimpleTestCase, override_settings
from django.urls import resolve
from rest_framework.test import APIRequestFactory, force_authenticate

from src.apps.auto_api.enums import MethodEnum
from src.apps.auto_api.enums.execution_trace import ApiCaseTraceSourceType, ApiCaseTraceStatus
from src.apps.auto_api.models import (
    ApiAuthConfig, ApiCaseDetailed, ApiCaseDetailedParameter, ApiCaseExecutionStep,
    ApiCaseExecutionTrace, ApiCaseRelease, ApiInfo, ApiInfoHttpConfig,
)
from src.apps.auto_api.selectors.case_list_execution import ApiCaseListExecutionSelector
from src.apps.auto_api.selectors.test_points import ApiTestPointSelector
from src.apps.auto_api.services.api_info.version import ApiInfoVersionService
from src.apps.auto_api.services.execution.cases.test_case import TestCase as CaseRunner
from src.apps.auto_api.tests import test_case_publication_lifecycle as fixtures
from src.apps.test_center.enums.environment import AutoTypeEnum
from src.apps.test_center.models import TestObject
from src.apps.test_center.services.results.execution_result import ExecutionResultService
from src.apps.system.models import CacheData
from src.apps.user.models import Role
from src.interfaces.mcp.authentication import MangoAuthorizationMiddleware
from src.interfaces.mcp.tools.api.case_tools.revision import register_case_revision_tools
from src.interfaces.mcp.tools.api.case_tools.execution import register_case_execution_tools
from src.interfaces.mcp.tools.api.api_info import register_api_info_tools


class RelationalVersionsEndToEndTests(SimpleTestCase):
    restore_connection = fixtures.ApiCasePublicationLifecycleTests.restore_connection

    def test_cli_version_catalog_resolves_to_the_actual_backend_actions(self):
        import subprocess
        from pathlib import Path

        root = Path(__file__).resolve().parents[5]
        output = subprocess.run(['node', '--input-type=module', '-e',
            'import {catalog} from "./src/catalog.js"; console.log(JSON.stringify(catalog));'],
            cwd=root / 'MangoCLI', capture_output=True, text=True, check=True, timeout=15)
        commands = {item['command']: item for item in json.loads(output.stdout)}
        expected = {
            'checkout-api-info-release-to-editing': 'checkout',
            'create-api-info-release-from-current': 'freeze',
            'publish-api-info-release': 'publish',
            'delete-api-info-release': 'delete_version',
            'checkout-api-case-revision-to-editing': 'checkout',
            'create-api-case-revision-from-current': 'freeze',
            'delete-api-case-revision': 'delete_version',
        }
        for command, action in expected.items():
            with self.subTest(command=command):
                spec = commands[command]
                endpoint = resolve(f"/api/{spec['path']}")
                self.assertEqual(endpoint.func.actions[spec['method'].lower()], action)

    def setUp(self):
        fixtures.ApiCasePublicationLifecycleTests.setUp(self)
        storage = override_settings(STORAGES={'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'}})
        storage.enable()
        self.addCleanup(storage.disable)
        with self.memory.schema_editor() as editor:
            for model in (TestObject, ApiAuthConfig, ApiCaseExecutionStep, CacheData, Role):
                if model._meta.db_table not in self.memory.introspection.table_names():
                    editor.create_model(model)
        self.paths = []
        paths = self.paths

        class Endpoint(BaseHTTPRequestHandler):
            def do_GET(self):
                paths.append(self.path)
                body = json.dumps({'ok': True}).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Endpoint)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        TestObject.objects.create(project_product=self.product, environment=0,
            auto_type=AutoTypeEnum.API.value, name='隔离 HTTP 服务', value=f'http://127.0.0.1:{server.server_port}')
        self.api = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='查询资源')
        from src.apps.auto_api.tests.info_version_fixtures import http_version
        self.revision = http_version(self.api, configuration={'method': MethodEnum.GET.value, 'url': '/items'})
        self.http = self.revision.http_config
        self.step = ApiCaseDetailed.objects.create(release=self.draft, api_info=self.api,
            api_info_release=self.revision, case_sort=1)
        self.parameter = ApiCaseDetailedParameter.objects.create(case_detailed=self.step, name='独立查询验证',
            is_test_point=True, ass_json_all={'ok': True})
        self.user = self.case.case_people
        self.factory = APIRequestFactory()
        self.tools = {}

        def tool():
            def register(function):
                self.tools[function.__name__] = function
                return function
            return register

        register_case_revision_tools(SimpleNamespace(tool=tool))
        register_case_execution_tools(SimpleNamespace(tool=tool))
        register_api_info_tools(SimpleNamespace(tool=tool))
        self.mcp_server = FastMCP('relational-version-isolated-test', middleware=[MangoAuthorizationMiddleware()])
        for function in self.tools.values():
            def adapt(handler):
                @wraps(handler)
                async def transport(*args, **kwargs):
                    return await sync_to_async(handler, thread_sensitive=True)(*args, **kwargs)
                return transport
            self.mcp_server.tool()(adapt(function))
        patches = (
            patch('src.apps.user.services.authorization.permission.PermissionMenuService.is_effective_super_admin',
                  return_value=True),
            patch('src.apps.auto_api.services.api_case.global_variable.ApiCaseGlobalVariableService.list_public',
                  return_value=[]),  # SQLite 不支持全局变量 JSON 环境筛选；本 fixture 无全局变量。
            patch('src.apps.auto_api.services.execution.base.api_base_test_setup.base_request.CacheDataValue.get_cache_value',
                  return_value=5),
            patch('src.interfaces.mcp.tools.api.case_tools.revision.current_user', return_value=self.user),
            patch('src.interfaces.mcp.tools.api.api_info.current_user', return_value=self.user),
            patch('src.apps.auto_api.services.api_case.version.TestCenterQuerySelector.has_project_product_owner',
                  return_value=True),
            patch('src.apps.auto_api.services.api_case.version.ApiCaseVersionService.verify_product_owner'),
            patch('src.apps.auto_api.services.api_case.version.ApiCaseVersionService.sync_publication_todos'),
        )
        for boundary in patches:
            boundary.start()
            self.addCleanup(boundary.stop)

    def token(self):
        self.case.refresh_from_db()
        return self.case.update_time.isoformat()

    @override_settings(RESULT_DATA_TO_FILE=False)
    def test_single_step_debug_runs_and_restores_context_across_rest_and_mcp(self):
        second = ApiCaseDetailed.objects.create(
            release=self.draft, api_info=self.api, api_info_release=self.revision, case_sort=2,
        )
        ApiCaseDetailedParameter.objects.create(case_detailed=second, name='第二步', ass_json_all={'ok': True})
        path = '/api/api/case/step/debug'
        request = self.factory.post(path, {
            'case_id': self.case.id, 'case_detailed_id': self.step.id, 'test_env': 0,
        }, format='json')
        force_authenticate(request, user=SimpleNamespace(
            user_obj=self.user, is_authenticated=True, get=lambda key: getattr(self.user, key),
        ))
        lock_path = 'src.apps.auto_api.services.execution.cases.test_case_parts.execution.'
        with patch(lock_path + 'acquire_mysql_lock', return_value=True), \
                patch(lock_path + 'release_mysql_lock'), \
                patch('src.interfaces.mcp.tools.api.case_tools.execution.current_user', return_value=self.user):
            first = resolve(path).func(request).data
            self.assertEqual(first['code'], 200, first)
            result = self.mcp('debug_api_case_step', {
                'case_id': self.case.id, 'case_detailed_id': second.id, 'test_env_id': 0,
            })
            ApiCaseDetailedParameter.objects.filter(id=self.parameter.id).update(ass_json_all={'ok': False})
            failed = self.mcp('debug_api_case_step', {
                'case_id': self.case.id, 'case_detailed_id': self.step.id, 'test_env_id': 0,
                'context_id': first['data']['context_id'],
            })
            blocked = self.mcp('debug_api_case_step', {
                'case_id': self.case.id, 'case_detailed_id': second.id, 'test_env_id': 0,
                'context_id': first['data']['context_id'],
            })

        self.assertTrue(result['success'], result)
        self.assertEqual(result['data']['context_id'], first['data']['context_id'])
        self.assertEqual(result['data']['restored_from_step_id'], self.step.id)
        self.assertEqual(result['data']['run_result']['case_release_id'], self.draft.id)
        self.assertFalse(failed['success'], failed)
        failed_trace = ApiCaseExecutionTrace.objects.get(trace_id=failed['details']['run_result']['trace_id'])
        self.assertEqual(failed_trace.status, ApiCaseTraceStatus.FAIL)
        self.assertFalse(blocked['success'], blocked)
        self.assertEqual(blocked['error_code'], 'API_CASE_STEP_DEBUG_1117')
        self.assertEqual(self.paths, ['/items', '/items', '/items'])
        trace = ApiCaseExecutionTrace.objects.get(trace_id=result['data']['run_result']['trace_id'])
        self.assertEqual(trace.source_type, ApiCaseTraceSourceType.MCP)
        self.assertEqual(trace.status, ApiCaseTraceStatus.SUCCESS)
        self.assertTrue(trace.summary['partial_execution'])
        self.assertTrue(trace.summary['execution_result_id'])

    def mcp(self, name, arguments):
        access = AccessToken(token='isolated-test', client_id='isolated-test', subject=str(self.user.id),
                             scopes=[], claims={'is_super_admin': True})

        async def request():
            with patch.object(MangoAuthorizationMiddleware, '_access', new=AsyncMock(return_value=access)):
                async with Client(self.mcp_server) as client:
                    self.assertIn(name, {tool.name for tool in await client.list_tools()})
                    response = await client.call_tool(name, arguments)
                    self.assertFalse(response.is_error)
                    return response.data

        return async_to_sync(request)()

    def test_new_info_version_tools_are_discoverable_on_authenticated_root_and_api_servers(self):
        from src.interfaces.mcp.server import mcp_asgi_app
        expected = {'create_api_info_release_from_current', 'publish_api_info_release',
                    'checkout_api_info_release_to_editing', 'delete_api_info_release'}
        access = AccessToken(token='isolated-test', client_id='isolated-test', subject=str(self.user.id),
            scopes=[], claims={'is_super_admin': True})

        async def discover():
            with patch.object(MangoAuthorizationMiddleware, '_access', new=AsyncMock(return_value=access)):
                for domain in (None, 'api'):
                    async with Client(mcp_asgi_app(domain).fastmcp_server) as client:
                        names = {tool.name for tool in await client.list_tools()}
                        self.assertTrue(expected <= names, expected - names)
                        self.assertNotIn('publish_api_info_revision', names)
        async_to_sync(discover)()

    def rest(self, method, path, payload):
        request = getattr(self.factory, method)(path, payload, format='json')
        force_authenticate(request, user=SimpleNamespace(user_obj=self.user, is_authenticated=True))
        response = resolve(path).func(request)
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def test_case_version_endpoints_return_readable_creation_time(self):
        version = ApiCaseRelease.objects.create(api_case=self.case, status='prepublished')
        ApiCaseRelease.objects.filter(pk=version.pk).update(
            create_time=datetime(2026, 12, 11, 18, 13, 7, 123456),
        )
        versions = self.rest('get', '/api/api/case/version', {'case_id': self.case.id})['data']
        summary = next(item for item in versions if item['id'] == version.id)
        detail = self.rest('get', '/api/api/case/version/detail', {'id': version.id})['data']

        for item in (summary, detail):
            self.assertEqual(item['create_time'], '2026-12-11 18:13:07')
            self.assertEqual(item['expected_update_time'], self.token())

    def test_info_publication_filter_includes_changed_drafts_in_published_before_paging(self):
        from datetime import timedelta
        from django.utils import timezone
        from src.apps.auto_api.tests.info_version_fixtures import http_version

        unpublished = self.api
        published = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='已发布接口')
        changed = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='已发布且有修改')
        http_version(unpublished, status='draft')
        for info, publication_time in ((published, timezone.now()), (changed, timezone.now() - timedelta(days=1))):
            http_version(info, status='draft')
            version = http_version(info, status='published', version_no=1)
            type(version).objects.filter(pk=version.pk).update(published_at=publication_time)
        path = '/api/api/info'
        query = {'summary': 'true', 'pageSize': 1, 'publication_status__in': 'published'}

        first = self.rest('get', path, query)
        second = self.rest('get', path, {**query, 'page': 2})
        for result in (first, second):
            self.assertEqual(result['code'], 200, result)
            self.assertEqual(result['totalSize'], 2)
        self.assertEqual({row['publication_status'] for row in first['data'] + second['data']},
                         {'published', 'draft_changed'})
        selected = self.rest('get', path, {**query, 'publication_status__in': 'unpublished'})
        self.assertEqual([row['id'] for row in selected['data']], [unpublished.id])
        all_states = self.rest('get', path, {**query, 'publication_status__in': 'published,unpublished'})
        self.assertEqual(all_states['totalSize'], 3)

    def test_info_url_search_matches_current_urls_before_paging(self):
        from src.apps.auto_api.tests.info_version_fixtures import http_version

        path = '/example/resource_items'
        first = self.api
        second = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='匹配接口')
        unrelated = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='其他接口')
        http_version(first, status='draft', configuration={'url': f'{path}/details'})
        http_version(second, status='draft', configuration={'url': path})
        http_version(unrelated, status='draft', configuration={'url': '/example/resource-items'})
        http_version(unrelated, status='published', version_no=1, configuration={'url': path})

        endpoint = '/api/api/info'
        for summary in ('true', 'false'):
            with self.subTest(summary=summary):
                for page, api in ((1, second), (2, first)):
                    result = self.rest('get', endpoint,
                        {'url': path, 'page': page, 'pageSize': 1, 'summary': summary})
                    self.assertEqual(result['code'], 200, result)
                    self.assertEqual(result['totalSize'], 2)
                    self.assertEqual([row['id'] for row in result['data']], [api.id])
                    self.assertIn(path, result['data'][0]['url'])

        unmatched = self.rest('get', endpoint, {'url': '/example/missing', 'summary': 'true'})
        self.assertEqual(unmatched['code'], 200, unmatched)
        self.assertEqual(unmatched['data'], [])

    def test_info_url_search_explains_invalid_path_variables(self):
        from src.apps.auto_api.tests.info_version_fixtures import http_version

        http_version(self.api, status='draft', configuration={'url': '/example/${{id}}'})
        endpoint = '/api/api/info'
        for url in ('{id}', '/example/{id}'):
            with self.subTest(url=url):
                invalid = self.rest('get', endpoint, {'url': url, 'summary': 'true'})
                self.assertEqual(invalid['code'], 31234)
                self.assertIn('/url/${{id}}', invalid['msg'])

        for url in ('/example/${{id}}', '${{id}}', 'example'):
            with self.subTest(url=url):
                result = self.rest('get', endpoint, {'url': url, 'summary': 'true'})
                self.assertEqual(result['code'], 200, result)
                self.assertEqual([row['id'] for row in result['data']], [self.api.id])

    def test_info_version_filter_matches_any_selected_version_without_duplicate_interfaces(self):
        from src.apps.auto_api.tests.info_version_fixtures import http_version

        http_version(self.api, status='frozen')
        http_version(self.api, status='deprecated', version_no=1)
        http_version(self.api, status='published', version_no=2)
        other = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='仅草稿')
        http_version(other, status='draft')
        path = '/api/api/info'
        for selected in ('frozen', 'deprecated', 'published', 'frozen,deprecated'):
            with self.subTest(selected=selected):
                response = self.rest('get', path, {'summary': 'true', 'version_status__in': selected})
                self.assertEqual(response['code'], 200, response)
                self.assertEqual(response['totalSize'], 1)
                self.assertEqual([row['id'] for row in response['data']], [self.api.id])

    def test_case_version_tabs_include_history_regardless_of_current_publication_state(self):
        ApiCaseRelease.objects.create(api_case=self.case, status='deprecated', version_no=1)
        ApiCaseRelease.objects.create(api_case=self.case, status='retired', version_no=2)
        ApiCaseRelease.objects.create(api_case=self.case, status='published', version_no=3)
        ApiCaseRelease.objects.create(api_case=self.case, status='frozen')
        ApiCaseRelease.objects.create(api_case=self.case, status='frozen')
        other = type(self.case).objects.create(project_product=self.product, module=self.case.module,
                                              case_people=self.user, name='仅草稿的用例')
        ApiCaseRelease.objects.create(api_case=other, status='draft')
        for status in ('frozen', 'published', 'deprecated', 'retired'):
            with self.subTest(status=status):
                response = self.rest('get', '/api/api/case', {
                    'version_status': status, 'page': 1, 'pageSize': 1,
                })
                self.assertEqual(response['code'], 200, response)
                self.assertEqual(response['totalSize'], 1)
                self.assertEqual([row['id'] for row in response['data']], [self.case.id])

    def test_case_list_publication_filters_are_mutually_exclusive(self):
        ApiCaseRelease.objects.create(api_case=self.case, status='published', version_no=1)
        ApiCaseRelease.objects.create(api_case=self.case, status='prepublished')
        published = type(self.case).objects.create(project_product=self.product, module=self.case.module,
                                                  case_people=self.user, name='已有当前发布的用例')
        ApiCaseRelease.objects.create(api_case=published, status='draft')
        ApiCaseRelease.objects.create(api_case=published, status='published', version_no=1)
        editing = type(self.case).objects.create(project_product=self.product, module=self.case.module,
                                                case_people=self.user, name='已取消发布的用例')
        ApiCaseRelease.objects.create(api_case=editing, status='draft')
        ApiCaseRelease.objects.create(api_case=editing, status='frozen')
        ApiCaseRelease.objects.create(api_case=editing, status='deprecated', version_no=1)
        ApiCaseRelease.objects.create(api_case=editing, status='retired', version_no=2)
        for status, expected in (('unpublished', editing.id), ('prepublished', self.case.id),
                                 ('published', published.id)):
            with self.subTest(status=status):
                response = self.rest('get', '/api/api/case', {
                    'publication_status': status, 'page': 1, 'pageSize': 20,
                })
                self.assertEqual(response['code'], 200, response)
                self.assertEqual(response['totalSize'], 1)
                self.assertEqual([row['id'] for row in response['data']], [expected])

    def test_checkout_preview_blocks_a_case_under_prepublication(self):
        case = type(self.case).objects.create(
            id=7626, project_product=self.product, module=self.case.module,
            case_people=self.user, name='预发布检出验证',
        )
        draft = ApiCaseRelease.objects.create(id=20676, api_case=case, status='draft')
        candidate = ApiCaseRelease.objects.create(id=9265, api_case=case, status='prepublished')
        published = ApiCaseRelease.objects.create(api_case=case, status='published', version_no=1)
        preview_tool = 'preview_checkout_api_case_revision_impact'
        for source in (candidate, published):
            with self.subTest(release_id=source.id):
                payload = {'case_id': case.id, 'release_id': source.id}
                response = self.mcp(preview_tool, payload)
                self.assertFalse(response['success'], response)
                self.assertEqual(response['error_code'], '43202')
                self.assertIn('请先退回未发布', response['message'])
                result = self.rest('post', '/api/api/case/version/checkout', {
                    **payload, 'expected_update_time': case.update_time.isoformat(),
                })
                self.assertEqual(result['code'], 43202, result)
        self.assertTrue(ApiCaseRelease.objects.filter(pk=draft.id, status='draft').exists())
        self.assertTrue(ApiCaseRelease.objects.filter(pk=candidate.id, status='prepublished').exists())

        candidate.status = 'frozen'
        candidate.save(update_fields=['status'])
        response = self.mcp(preview_tool, {'case_id': case.id, 'release_id': candidate.id})
        self.assertTrue(response['success'], response)
        self.assertTrue(response['data']['overwrites_draft'])
        self.assertEqual(response['data']['expected_update_time'], case.update_time.isoformat())

    def test_case_list_formats_update_time_and_retains_the_version_token(self):
        from django.utils import timezone

        updated = timezone.now().replace(microsecond=314182)
        type(self.case).objects.filter(pk=self.case.pk).update(update_time=updated)
        display_time = updated.strftime('%Y-%m-%d %H:%M:%S')
        for paging in ({}, {'page': 1, 'pageSize': 20}):
            with self.subTest(paging=paging):
                response = self.rest('get', '/api/api/case', paging)
                self.assertEqual(response['code'], 200, response)
                row = next(item for item in response['data'] if item['id'] == self.case.id)
                self.assertEqual(row['update_time'], display_time)
                self.assertEqual(row['update_time_display'], display_time)
                self.assertEqual(row['expected_update_time'], updated.isoformat())
        freeze_url = '/api/api/case/version/freeze'
        stale = self.rest('post', freeze_url, {'case_id': self.case.id, 'expected_update_time': display_time})
        self.assertEqual(stale['code'], 43201, stale)
        current = self.rest('post', freeze_url,
                            {'case_id': self.case.id, 'expected_update_time': row['expected_update_time']})
        self.assertEqual(current['code'], 200, current)

    def test_delete_info_history_and_unpublished_config_but_keep_current_version(self):
        from src.apps.auto_api.models import GrpcMethodDefinition, GrpcServiceDefinition
        from src.apps.auto_api.tests.info_version_fixtures import http_version

        with self.memory.schema_editor() as editor:
            editor.create_model(GrpcServiceDefinition)
            editor.create_model(GrpcMethodDefinition)
        path = '/api/api/info/release'
        current = http_version(self.api, status='published', version_no=2)
        for transport, number, status in (('query', 1, 'deprecated'), ('json', None, 'frozen')):
            with self.subTest(transport=transport, status=status):
                version_id = http_version(self.api, version_no=number, status=status).id
                payload = {'api_info_id': self.api.id, 'release_id': version_id}
                if transport == 'query':
                    request = self.factory.delete(path, query_params=payload)
                    force_authenticate(request, user=SimpleNamespace(user_obj=self.user, is_authenticated=True))
                    data = resolve(path).func(request).data
                else:
                    data = self.rest('delete', path, payload)
                self.assertEqual(data['code'], 200, data)
                self.assertEqual(data['data'], {'release_id': version_id})
                self.assertFalse(self.api.versions.filter(id=version_id).exists())
        for version in (current, http_version(self.api, status='draft')):
            data = self.rest('delete', path, {'api_info_id': self.api.id, 'release_id': version.id})
            self.assertEqual(data['code'], 31054, data)
            self.assertTrue(self.api.versions.filter(id=version.id).exists())

    def test_delete_case_history_with_query_params_but_keep_active_configurations(self):
        path = '/api/api/case/version'
        current = ApiCaseRelease.objects.create(api_case=self.case, status='published', version_no=3)
        for number, state in ((1, 'deprecated'), (2, 'retired')):
            history = ApiCaseRelease.objects.create(api_case=self.case, status=state, version_no=number)
            payload = {'case_id': self.case.id, 'release_id': history.id, 'expected_update_time': self.token()}
            request = self.factory.delete(path, query_params=payload)
            force_authenticate(request, user=SimpleNamespace(user_obj=self.user, is_authenticated=True))
            data = resolve(path).func(request).data
            self.assertEqual(data['code'], 200, data)
            self.assertFalse(self.case.versions.filter(id=history.id).exists())
        candidate = ApiCaseRelease.objects.create(api_case=self.case, status='prepublished')
        for version in (self.draft, candidate, current):
            data = self.rest('delete', path, {'case_id': self.case.id, 'release_id': version.id,
                                             'expected_update_time': self.token()})
            self.assertEqual(data['code'], 43207, data)
            self.assertTrue(self.case.versions.filter(id=version.id).exists())
        ApiCaseRelease.objects.filter(id=current.id).update(status='retired')
        data = self.rest('delete', path, {'case_id': self.case.id, 'release_id': current.id,
                                         'expected_update_time': self.token()})
        self.assertEqual(data['code'], 43208, data)

    def freeze(self):
        response = self.rest('post', '/api/api/case/version/freeze',
                             {'case_id': self.case.id, 'expected_update_time': self.token()})
        self.assertEqual(response['code'], 200, response)
        return response['data']['id']

    def execute(self, version_id):
        runner = CaseRunner(self.user.id, 0, self.case.id, release_id=version_id)
        result = runner.test_case()
        self.assertTrue(result.execution_finalized, result.error_message)
        trace = ApiCaseExecutionTrace.objects.get(trace_id=result.trace_id)
        self.assertEqual(int(trace.summary['case_release_id']), version_id)
        self.assertIsNotNone(trace.finished_at)
        self.assertTrue(ApiCaseExecutionStep.objects.filter(trace=trace).exists())
        return result

    def test_rest_freeze_real_http_execution_mcp_publish_and_readback(self):
        version_id = self.freeze()
        from src.apps.auto_api.tests.info_version_fixtures import http_version
        http_version(self.api, configuration={'url': '/changed-editing-url'}, status='draft')
        result = self.execute(version_id)
        self.assertEqual(result.status, 1, result.error_message)
        self.assertEqual(self.paths, ['/items'])
        saved = ExecutionResultService.save_result(source_type=ExecutionResultService.SOURCE_PAGE,
            target_type=ExecutionResultService.TARGET_API_CASE, target_id=self.case.id,
            result_data=result.model_dump(), test_env=0, release_id=version_id, trace_id=result.trace_id)
        self.assertEqual(ExecutionResultService.load_result_data(saved)['case_release_id'], version_id)
        for status in ('prepublished', 'published'):
            response = self.mcp('update_api_case_publication_status', {
                'case_id': self.case.id, 'target_status': status, 'release_id': version_id,
                'expected_update_time': self.token()})
            self.assertTrue(response['success'], response)
        version = ApiCaseRelease.objects.get(pk=version_id)
        self.assertEqual(version.status, 'published')
        self.assertEqual(version.version_no, 1)
        history = self.rest('get', '/api/system/execution/result/list', {
            'target_type': 'api_case', 'target_id': self.case.id,
        })
        self.assertEqual(history['data'][0]['version_label'], '已发布 V1')
        detail = self.rest('get', '/api/api/case/version/detail', {'id': version_id})
        self.assertEqual(detail['code'], 200, detail)
        self.assertEqual(detail['data']['steps'][0]['parameters'][0]['name'], '独立查询验证')
        self.assertEqual(ApiTestPointSelector.ids(version_id),
                         [version.steps.get().parameters.get().id])
        displayed = ApiCaseListExecutionSelector.collect([self.case.id])[self.case.id]
        self.assertEqual(displayed['status'], 1)
        self.assertEqual(displayed['trace_id'], result.trace_id)
        self.assertEqual(self.parameter.__class__.objects.get(pk=self.parameter.pk).name, '独立查询验证')

    def test_editing_result_follows_matching_snapshot_after_prepublish(self):
        step = self.parameter.case_detailed
        version_id = self.freeze()
        result = self.execute(version_id)
        self.assertEqual(result.status, 1, result.error_message)
        saved = ExecutionResultService.save_result(
            source_type=ExecutionResultService.SOURCE_PAGE,
            target_type=ExecutionResultService.TARGET_API_CASE, target_id=self.case.id,
            result_data=result.model_dump(), test_env=0, release_id=version_id, trace_id=result.trace_id,
        )
        response = self.mcp('update_api_case_publication_status', {
            'case_id': self.case.id, 'target_status': 'prepublished', 'release_id': version_id,
            'expected_update_time': self.token(),
        })
        self.assertTrue(response['success'], response)
        snapshot_step = ApiCaseRelease.objects.get(pk=version_id).steps.get()
        snapshot_parameter = snapshot_step.parameters.get()
        prepublished_result = self.execute(version_id)
        saved_prepublished = ExecutionResultService.save_result(
            source_type=ExecutionResultService.SOURCE_PAGE,
            target_type=ExecutionResultService.TARGET_API_CASE, target_id=self.case.id,
            result_data=prepublished_result.model_dump(), test_env=0,
            release_id=version_id, trace_id=prepublished_result.trace_id,
        )
        path = '/api/system/execution/result/list'
        common = {'target_type': 'api_case', 'target_id': self.case.id, 'current_configuration_only': 1}
        editing = {**common, 'api_case_editing': 1}
        response = self.rest('get', path, editing)
        self.assertEqual(response['code'], 200, response)
        self.assertEqual(len(response['data']), 1)
        row = response['data'][0]
        self.assertEqual(int(row['id']), saved.id)
        self.assertEqual(int(row['release_id']), version_id)
        self.assertEqual(row['editing_configuration_map'], {
            'step_ids': {str(snapshot_step.id): str(step.id)},
            'parameter_ids': {str(snapshot_parameter.id): str(self.parameter.id)},
        })
        history = self.rest('get', path, {'target_type': 'api_case', 'target_id': self.case.id})
        self.assertEqual([int(item['id']) for item in history['data']], [saved_prepublished.id, saved.id])
        self.assertEqual({item['version_label'] for item in history['data']}, {f'预发布 #{version_id}'})
        self.parameter.ass_json_all = {'ok': False}
        self.parameter.save(update_fields=['ass_json_all'])
        self.assertEqual(self.rest('get', path, editing)['data'], [])
        version_view = self.rest('get', path, {**common, 'release_id': version_id})
        self.assertEqual(int(version_view['data'][0]['id']), saved_prepublished.id)
        self.assertNotIn('editing_configuration_map', version_view['data'][0])

    def test_failed_assertion_keeps_trace_and_cannot_be_submitted(self):
        self.parameter.ass_json_all = {'ok': False}
        self.parameter.save(update_fields=['ass_json_all'])
        version_id = self.freeze()
        result = self.execute(version_id)
        self.assertEqual(result.status, 0)
        self.assertTrue(result.error_message)
        from src.apps.auto_api.exceptions import AutoApiError
        with self.assertRaises(AutoApiError):
            self.tools['update_api_case_publication_status'](self.case.id, 'prepublished', self.token(), version_id)
        self.assertEqual(ApiCaseRelease.objects.get(pk=version_id).status, 'frozen')
        self.assertEqual(self.paths, ['/items'])

    def test_rest_stale_token_rejects_freeze_without_partial_version(self):
        before = ApiCaseRelease.objects.count()
        response = self.rest('post', '/api/api/case/version/freeze',
            {'case_id': self.case.id, 'expected_update_time': '2000-01-01T00:00:00Z'})
        self.assertNotEqual(response['code'], 200)
        self.assertEqual(ApiCaseRelease.objects.count(), before)

    def test_info_mcp_freeze_publish_real_http_run_and_rest_version_readback(self):
        from src.apps.auto_api.tests.info_version_fixtures import http_version
        http_version(self.api, configuration={'url': '/items'}, status='draft')
        frozen = self.mcp('create_api_info_release_from_current', {'api_info_id': self.api.id})
        self.assertTrue(frozen['success'], frozen)
        self.assertEqual(frozen['data']['status'], 'frozen')
        release_id = frozen['data']['release_id']
        frozen_detail = self.rest('get', '/api/api/info/release/detail', {'id': release_id})
        self.assertEqual(frozen_detail['data']['status'], 'frozen')
        self.assertEqual(frozen_detail['data']['version_label'], '冻结配置')
        published = self.mcp('publish_api_info_release', {'api_info_id': self.api.id, 'release_id': release_id})
        self.assertTrue(published['success'], published)
        self.assertEqual(published['data']['release_id'], release_id)
        response = self.mcp('run_api_info', {'api_info_id': self.api.id, 'release_id': release_id, 'test_env_id': 0})
        self.assertTrue(response['success'], response)
        self.assertEqual(self.paths, ['/items'])
        detail = self.rest('get', '/api/api/info/release/detail', {'id': release_id})
        self.assertEqual(detail['code'], 200, detail)
        self.assertEqual(detail['data']['configuration']['url'], '/items')
        self.assertNotIn('payload', detail['data'])
        from src.apps.test_center.models import ExecutionResult
        result = ExecutionResult.objects.filter(target_type='api_info', target_id=self.api.id).get()
        self.assertEqual(result.release_id, release_id)
        self.assertIsNone(result.revision_id)
        history = self.rest('get', '/api/system/execution/result/list', {
            'target_type': 'api_info', 'target_id': self.api.id,
        })
        self.assertEqual(int(history['data'][0]['id']), result.id)
        self.assertEqual(history['data'][0]['version_label'], f"已发布 {detail['data']['version_label']}")

    def test_info_rest_rejects_foreign_version_and_checkout_is_a_demo_guarded_write(self):
        from src.apps.auto_api.tests.info_version_fixtures import http_version
        from src.interfaces.mcp.server import _tool_operation
        foreign = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='其他接口')
        version = http_version(foreign, status='draft')
        response = self.rest('post', '/api/api/info/release', {'api_info_id': self.api.id, 'release_id': version.id})
        self.assertNotEqual(response['code'], 200)
        version.refresh_from_db()
        self.assertEqual(version.status, 'draft')
        self.assertEqual(_tool_operation('checkout_api_info_release_to_editing'), 'update')
