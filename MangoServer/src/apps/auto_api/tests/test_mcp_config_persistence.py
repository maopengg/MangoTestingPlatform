from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from django.db import connections, transaction

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.models import (
    ApiInfo, ApiInfoMcpConfig, ApiInfoHttpConfig, ApiInfoWebSocketConfig,
    ApiInfoGrpcConfig, ApiInfoRevision, ApiInfoRelease,
)
from src.apps.auto_api.services.api_info.mutation import ApiInfoMutationService
from src.apps.auto_api.services.api_info.runtime import ApiInfoRuntimeService as Runtime
from src.apps.auto_api.services.api_info.version import ApiInfoRevisionService
from src.apps.auto_api.services.protocols.mcp import McpProtocolClient
from src.apps.auto_api.services.execution.base.api_base_test_setup import APIBaseTestSetup
from src.apps.auto_api.services.execution.base.api_base_test_setup.request_body import prepare_request_body
from src.apps.auto_api.schemas.execution import ApiExecutionRequest
from src.common.testing import ObtainTestData


class McpConfigPersistenceTests(TestCase):
    """真实 ORM 保存/回读，仅建临时 SQLite 表，不连接环境库、不运行迁移。"""

    models = (ApiInfo, ApiInfoMcpConfig, ApiInfoHttpConfig, ApiInfoWebSocketConfig,
              ApiInfoGrpcConfig, ApiInfoRevision, ApiInfoRelease)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.directory = TemporaryDirectory(prefix='mango-mcp-config-')
        cls.alias = 'isolated_mcp_config'
        config = deepcopy(connections['default'].settings_dict)
        config.update(ENGINE='django.db.backends.sqlite3', NAME=str(Path(cls.directory.name) / 'config.db'),
                      USER='', PASSWORD='', HOST='', PORT='', OPTIONS={}, TIME_ZONE=None)
        connections.databases[cls.alias] = config
        cls.connection = connections[cls.alias]
        with cls.connection.schema_editor() as editor:
            for model in cls.models:
                editor.create_model(model)
        cls.connection.disable_constraint_checking()

    @classmethod
    def tearDownClass(cls):
        cls.connection.close()
        del connections.databases[cls.alias]
        delattr(connections._connections, cls.alias)
        cls.directory.cleanup()
        super().tearDownClass()

    def setUp(self):
        for model in reversed(self.models):
            model.objects.using(self.alias).all()._raw_delete(self.alias)
        update_validated = ApiInfoMutationService.update_validated.__wrapped__
        def update_in_transaction(*args, **kwargs):
            with transaction.atomic(using=self.alias):
                return update_validated(ApiInfoMutationService, *args, **kwargs)
        guards = [patch.object(model, 'objects', model.objects.db_manager(self.alias)) for model in self.models]
        guards += [
            patch.object(ApiInfoMutationService, 'update_validated', side_effect=update_in_transaction),
            patch('src.apps.auto_api.services.api_info.mutation.ProductModuleService.validate_crud_binding'),
            patch('src.apps.auto_api.services.api_info.mutation.ApiConfigSnapshotService.capture_for_instance',
                  return_value=SimpleNamespace(snapshot={})),
            patch.object(ApiInfoMutationService, '_validate_definition'),
        ]
        for guard in guards:
            guard.start()
            self.addCleanup(guard.stop)
        self.info = ApiInfo.objects.create(project_product_id=1, module_id=1, name='示例 MCP',
            protocol_type='mcp', url='/mcp')
        self.schema = {'type': 'object', 'required': ['request_body'], 'properties': {
            'request_body': {'type': 'object', 'required': ['text'], 'properties': {'text': {'type': 'string'}}}}}
        ApiInfoMcpConfig.objects.create(api_info=self.info,
            binding_snapshot={'tool_name': 'ExampleTool', 'server_url': 'https://example.com/mcp',
                              'transport_type': 0, 'tool_type': 'tool'},
            input_schema=self.schema, schema_hash='fixture-schema')
        self.headers = {'Authorization': '${{example_authorization}}'}
        self.body = {'source_type': 'value', 'body': {'request_body': {'text': 'example'}}}

    def update(self, payload):
        return ApiInfoMutationService.update_definition(self.info.id, payload, record_config=False)

    def read(self):
        return Runtime.current_payload(ApiInfo.objects.get(id=self.info.id))

    def test_flat_headers_and_body_round_trip_to_protocol_table_and_schema_validation(self):
        self.update({'headers': self.headers, 'body_type': 'json', 'body_config': self.body})
        persisted = ApiInfoMcpConfig.objects.get(api_info=self.info)
        self.assertEqual(persisted.mcp_config['headers'], self.headers)
        self.assertEqual(persisted.mcp_config['body_config'], self.body)
        result = self.read()
        self.assertEqual(result['headers'], self.headers)
        self.assertEqual(result['body_config'], self.body)
        self.assertEqual(result['mcp_config'], persisted.mcp_config)
        self.assertEqual(result['mcp_binding']['input_schema'], self.schema)
        McpProtocolClient.validate_arguments(result['body_config']['body'], {'input_schema': self.schema})

    def test_headers_only_and_body_only_preserve_other_config_and_tool_identity(self):
        self.update({'headers': self.headers, 'body_config': self.body})
        before = deepcopy(self.read()['mcp_binding'])
        self.update({'headers': {}})
        self.assertEqual(self.read()['headers'], {})
        self.assertEqual(self.read()['body_config'], self.body)
        replacement = {'source_type': 'value', 'body': {'request_body': {'text': 'updated'}}}
        self.update({'body_config': replacement})
        result = self.read()
        self.assertEqual(result['headers'], {})
        self.assertEqual(result['body_config'], replacement)
        for key in ('tool_name', 'server_url', 'input_schema', 'schema_hash', 'transport_type'):
            self.assertEqual(result['mcp_binding'][key], before[key])

    def test_explicit_null_and_empty_values_are_not_replaced_with_old_values(self):
        self.update({'headers': self.headers, 'body_config': self.body})
        self.update({'headers': None, 'body_config': None})
        self.assertIsNone(self.read()['headers'])
        self.assertIsNone(self.read()['body_config'])
        self.update({'headers': {}, 'body_config': {}})
        self.assertEqual(self.read()['headers'], {})
        self.assertEqual(self.read()['body_config'], {})

    def test_metadata_only_save_does_not_erase_credentials_or_parameters(self):
        self.update({'headers': self.headers, 'body_config': self.body})
        before = deepcopy(self.read())
        self.update({'name': '已改名'})
        self.assertEqual(self.read(), before)

    def test_mcp_config_patch_preserves_body_and_outer_fields_have_explicit_precedence(self):
        self.update({'headers': self.headers, 'body_config': self.body})
        self.update({'mcp_config': {'timeout_seconds': 12}})
        self.assertEqual(self.read()['body_config'], self.body)
        self.assertEqual(self.read()['mcp_config']['timeout_seconds'], 12)
        self.update({'mcp_config': {'headers': {'X-Other': 'example'}}, 'headers': {}})
        self.assertEqual(self.read()['headers'], {})
        self.assertEqual(self.read()['mcp_config']['timeout_seconds'], 12)

    def test_readback_guard_still_rolls_back_inconsistent_write(self):
        self.update({'headers': self.headers, 'body_config': self.body})
        before = deepcopy(self.read())
        with patch.object(Runtime, 'sync_protocol_config'):
            with self.assertRaises(AutoApiError):
                self.update({'name': '不能保存', 'headers': {'X-New': 'example'}})
        self.assertEqual(self.read(), before)
        self.assertEqual(ApiInfo.objects.get(id=self.info.id).name, '示例 MCP')

    def test_old_frozen_payload_without_protocol_headers_keeps_original_headers(self):
        snapshot = {'protocol_type': 'mcp', 'headers': self.headers,
            'protocol_config': {'type': 'mcp', 'config': {
                'method': 7, 'body_type': 'json', 'body_config': self.body,
                'mcp_binding': {'tool_name': 'ExampleTool'}}}}
        before = deepcopy(snapshot)
        normalized = Runtime.normalize_payload(snapshot)
        self.assertEqual(normalized['headers'], self.headers)
        self.assertEqual(snapshot, before)

    def test_http_headers_and_body_are_unchanged_by_mcp_mapping(self):
        http = ApiInfo.objects.create(project_product_id=1, module_id=1, name='示例 HTTP',
                                      protocol_type='http', url='/example')
        ApiInfoHttpConfig.objects.create(api_info=http, method=1, url='/example', headers={'X-Old': 'example'},
            body_type='json', body_config=self.body)
        ApiInfoMutationService.update_definition(http.id, {'headers': {}}, record_config=False)
        current = Runtime.current_payload(ApiInfo.objects.get(id=http.id))
        self.assertEqual(current['headers'], {})
        self.assertEqual(current['body_config'], self.body)

    def test_saved_configuration_reaches_mock_transport_with_valid_arguments(self):
        self.update({'headers': self.headers, 'body_config': self.body})
        saved = self.read()
        binding = saved['mcp_binding']
        request = ApiExecutionRequest(method='MCP_CALL', protocol_type='mcp', body_type='json',
            url=binding['server_url'], headers=saved['headers'], body_config=saved['body_config'],
            mcp_tool_name=binding['tool_name'], mcp_config={'input_schema': binding['input_schema']})
        setup = APIBaseTestSetup.__new__(APIBaseTestSetup)
        setup.test_data = ObtainTestData()
        setup.test_data.set_cache('example_authorization', 'example-credential')
        with patch.object(setup, 'ensure_execution_context'), patch(
                'src.apps.auto_api.services.execution.base.api_base_test_setup.log.api.debug'):
            request = setup.request_data_clean(request)
        body = prepare_request_body(request, setup.test_data)
        with patch('src.apps.auto_api.services.protocols.mcp.ExternalMcpClient.call_tool_runtime',
                   return_value={'structuredContent': {'ok': True}}) as transport:
            response = McpProtocolClient(timeout=10).request(request, body, 0)
        self.assertEqual(transport.call_args.kwargs['headers'], {'Authorization': 'example-credential'})
        self.assertEqual(transport.call_args.kwargs['arguments'], self.body['body'])
        self.assertEqual(response.json, {'ok': True})

    def test_published_revision_remains_frozen_after_editing_config_changes(self):
        self.update({'headers': self.headers, 'body_config': self.body})
        frozen = Runtime.capture_revision_payload(ApiInfo.objects.get(id=self.info.id))
        revision = ApiInfoRevision.objects.create(api_info=self.info, revision_no=1, payload=frozen,
            checksum=ApiInfoRevisionService.checksum(frozen), snapshot_schema_version=2)
        release = ApiInfoRelease.objects.create(api_info=self.info, revision=revision,
            version_no=1, version_label='v1')
        self.update({'headers': {}, 'body_config': {'source_type': 'value', 'body': {'changed': True}}})
        revision.refresh_from_db(using=self.alias)
        self.assertEqual(revision.payload, frozen)
        formal = Runtime.resolve_runtime(self.info.id, release_id=release.id)
        self.assertEqual(formal.headers, self.headers)
        self.assertEqual(formal.body_config, self.body)
        self.assertEqual(self.read()['headers'], {})

    def test_registered_mcp_update_tool_uses_same_persistence_service(self):
        from src.interfaces.mcp.tools.api import api_info as tools_module
        tools = {}
        server = SimpleNamespace(tool=lambda: lambda function: tools.setdefault(function.__name__, function))
        tools_module.register_api_info_tools(server)
        with patch.object(tools_module, '_require_published_api_info_modify_confirmation', return_value=None), \
                patch.object(tools_module, 'mcp_current_user_id', return_value=None), \
                patch.object(tools_module.ApiInfoConfigService, 'find_duplicate_api_config', return_value=None), \
                patch('src.apps.auto_api.services.api_info.mutation.ApiConfigDiffService.record_instance_change'):
            result = tools['update_api_info'](api_info_id=self.info.id,
                headers=self.headers, body_type='json', body_config=self.body)
        self.assertEqual(result['data']['headers'], self.headers)
        self.assertEqual(result['data']['body_config'], self.body)
        self.assertEqual(self.read()['headers'], self.headers)
        detail = tools['get_api_info_detail'](api_info_id=self.info.id)
        self.assertEqual(detail['data']['headers'], self.headers)
        self.assertEqual(detail['data']['body_config'], self.body)

    def test_create_path_maps_flat_mcp_configuration_before_persisting(self):
        binding = self.read()['mcp_binding']
        with patch('src.apps.auto_api.services.api_info.mutation.save_model', return_value=self.info):
            ApiInfoMutationService.create_validated.__wrapped__(ApiInfoMutationService,
                {}, {'mcp_binding': binding, 'headers': self.headers, 'body_config': self.body},
                record_config=False)
        self.assertEqual(self.read()['headers'], self.headers)
        self.assertEqual(self.read()['body_config'], self.body)

    def test_template_body_is_saved_without_expanding_runtime_variables(self):
        template = {'source_type': 'template', 'body_text': '{"request_body":{"text":"${{example_text}}"}}'}
        original = deepcopy(template)
        self.update({'body_config': template, 'body_type': 'json'})
        self.assertEqual(self.read()['body_config'], template)
        self.assertEqual(template, original)
        data = ObtainTestData()
        data.set_cache('example_text', 'expanded')
        request = ApiExecutionRequest(method='MCP_CALL', url='https://example.com/mcp', protocol_type='mcp',
            body_type='json', body_config=self.read()['body_config'])
        self.assertEqual(prepare_request_body(request, data).request_body,
                         {'request_body': {'text': 'expanded'}})
