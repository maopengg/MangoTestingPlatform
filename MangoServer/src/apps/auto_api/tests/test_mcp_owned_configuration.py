from copy import deepcopy
from django.test import SimpleTestCase
from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.models import ApiInfoMcpConfig
from src.apps.auto_api.tests.test_mcp_config_persistence import McpConfigPersistenceTests


class McpOwnedConfigurationTests(SimpleTestCase):
    Fixtures = McpConfigPersistenceTests.Fixtures
    restore_connection = McpConfigPersistenceTests.restore_connection
    setUp = McpConfigPersistenceTests.setUp
    update = McpConfigPersistenceTests.update
    read = McpConfigPersistenceTests.read

    def test_saving_mcp_definition_persists_tool_snapshot_without_registry(self):
        self.update({'headers': self.headers, 'body_config': self.body})
        config = ApiInfoMcpConfig.objects.get(release__api_info=self.info, release__status='draft')
        self.assertEqual(config.binding_snapshot['tool_name'], 'ExampleTool')
        self.assertEqual(config.input_schema, self.schema)
        self.assertNotIn('mcp_tool', {field.name for field in config._meta.fields})

    def test_invalid_mcp_snapshot_cannot_silently_delete_valid_configuration(self):
        before = deepcopy(self.read())
        with self.assertRaises(AutoApiError):
            self.update({'mcp_binding': {}})
        self.assertEqual(self.read(), before)

    def test_reading_tool_definition_does_not_require_old_tool_records(self):
        data = self.read()['mcp_binding']
        self.assertEqual(data['tool_name'], 'ExampleTool')
        self.assertEqual(data['input_schema'], self.schema)
