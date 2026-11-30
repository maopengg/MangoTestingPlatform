from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase
from mangotools.exceptions import MangoToolsError

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.services.execution.base.case_base import CaseBase
from src.common.testing import ObtainTestData


class FrontCustomExpressionTests(SimpleTestCase):
    def setUp(self):
        stub = patch('src.apps.system.services.configuration.system_config.SystemConfigService.get_environment_display_names',
                     return_value={})
        stub.start()
        self.addCleanup(stub.stop)
        self.data = ObtainTestData()
        self.case = SimpleNamespace(front_custom=[], front_sql=[])
        self.setup = SimpleNamespace(test_data=self.data, ensure_execution_context=Mock())
        self.runner = CaseBase(self.setup, self.case, test_env=0, data_factory_configs=[])
        self.runner.case_data_factory.run_front = Mock()
        self.runner.init_headers = Mock()

    def run_front(self, variables):
        self.case.front_custom = variables
        self.runner.case_front_main()

    def test_random_expression_is_evaluated_once_and_reused(self):
        with patch('src.common.testing.test_data.Snowflake.snowflake_id', return_value=123456) as generate:
            self.run_front([
                {'key': 'resource_id', 'value': '${{number_snowflake_id()}}'},
                {'key': 'same_id', 'value': '${{resource_id}}'},
                {'key': 'resource_name', 'value': 'example_${{resource_id}}'},
            ])
            self.assertEqual(self.data.get_cache('resource_id'), '123456')
            self.assertEqual(self.data.get_cache('same_id'), '123456')
            self.assertEqual(self.data.replace('${{resource_id}}'), '123456')
            self.assertEqual(self.data.get_cache('resource_name'), 'example_123456')
            generate.assert_called_once_with()

    def test_generated_values_are_ready_before_context_and_factory(self):
        def check_cache():
            self.assertEqual(self.data.get_cache('resource_id'), '123456')
        self.setup.ensure_execution_context.side_effect = check_cache
        self.runner.case_data_factory.run_front.side_effect = check_cache
        with patch('src.common.testing.test_data.Snowflake.snowflake_id', return_value=123456):
            self.run_front([{'key': 'resource_id', 'value': '${{number_snowflake_id()}}'}])
        self.setup.ensure_execution_context.assert_called_once_with()
        self.runner.case_data_factory.run_front.assert_called_once_with()

    def test_cache_expressions_preserve_resolved_types(self):
        for value in (123, False, 0, [1, 2], {'enabled': True}):
            with self.subTest(value=value):
                self.data.set_cache('seed', value)
                self.run_front([{'key': 'resolved', 'value': '${{seed}}'}])
                actual = self.data.get_cache('resolved')
                self.assertEqual(actual, value)
                self.assertIs(type(actual), type(value))

    def test_nested_values_resolve_without_mutating_case_configuration(self):
        self.data.set_cache('seed', 123)
        variables = [{'key': 'payload', 'value': {'ids': ['${{seed}}'], 'name': 'example_${{seed}}'}}]
        original = deepcopy(variables)
        self.run_front(variables)
        self.assertEqual(self.data.get_cache('payload'), {'ids': [123], 'name': 'example_123'})
        self.assertEqual(variables, original)

    def test_invalid_expression_stops_before_factory_and_context(self):
        for expression in ('${{missing_value}}', '${{missing_method()}}'):
            with self.subTest(expression=expression):
                with self.assertRaises(MangoToolsError):
                    self.run_front([{'key': 'invalid', 'value': expression}])
                self.assertFalse(self.data.has_cache('invalid'))
                self.setup.ensure_execution_context.assert_not_called()
                self.runner.case_data_factory.run_front.assert_not_called()

    def test_unmatched_environment_does_not_evaluate_expression(self):
        self.run_front([
            {'key': 'environment_value', 'value': 'common'},
            {'key': 'environment_value', 'value': 'test', 'test_envs': [0]},
            {'key': 'environment_value', 'value': '${{missing_value}}', 'test_envs': [3]},
        ])
        self.assertEqual(self.data.get_cache('environment_value'), 'test')

    def test_literal_values_keep_existing_behavior(self):
        self.run_front([{'key': 'literal', 'value': 'plain'}, {'key': 'number', 'value': 7}])
        self.assertEqual(self.data.get_cache('literal'), 'plain')
        self.assertEqual(self.data.get_cache('number'), 7)

    def test_empty_configuration_is_still_rejected(self):
        for variable in ({'key': '', 'value': 'value'}, {'key': 'value', 'value': ''}):
            with self.subTest(variable=variable), self.assertRaises(AutoApiError):
                self.run_front([variable])
