from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from fastmcp.tools import Tool
from pydantic import ValidationError, validate_call

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.services.api_case.parameter_validation import ApiCaseParameterValidationService
from src.interfaces.mcp.tools.api.case_tools.complete import register_case_complete_tools
from src.interfaces.mcp.tools.api.case_tools.crud import register_case_crud_tools
from src.interfaces.mcp.tools.api.scenario import register_scenario_tools


class ToolRegistry:
    def __init__(self):
        self.tools = {}

    def tool(self):
        def register(function):
            self.tools[function.__name__] = function
            return function
        return register


class ApiTestPointSelectionTests(SimpleTestCase):
    def setUp(self):
        self.registry = ToolRegistry()
        register_scenario_tools(self.registry)
        register_case_complete_tools(self.registry)
        register_case_crud_tools(self.registry)

    def test_mcp_discovery_requires_boolean_without_default_or_null(self):
        for name in ('create_api_case_scenario', 'add_api_case_step'):
            with self.subTest(tool=name):
                schema = Tool.from_function(self.registry.tools[name]).parameters
                self.assertIn('is_test_point', schema['required'])
                field = schema['properties']['is_test_point']
                self.assertEqual(field['type'], 'boolean')
                self.assertNotIn('default', field)
                self.assertNotIn('anyOf', field)

    def test_missing_null_and_coerced_boolean_rejected_before_any_query(self):
        for name, args in (('create_api_case_scenario', {'step_id': 1, 'name': 'Example'}),
                           ('add_api_case_step', {'case_id': 1, 'api_info_id': 1})):
            tool = validate_call(self.registry.tools[name])
            for values in ({}, {'is_test_point': None}, {'is_test_point': 1}, {'is_test_point': 'true'}):
                with self.subTest(tool=name, values=values), self.assertRaises(ValidationError):
                    tool(**args, **values)

    def test_create_preserves_explicit_true_and_false(self):
        module = 'src.interfaces.mcp.tools.api.scenario'
        for flag in (True, False):
            with self.subTest(flag=flag), \
                    patch(f'{module}.ApiQuerySelector.api_case_detailed') as steps, \
                    patch(f'{module}._require_published_api_case_modify_confirmation', return_value=None), \
                    patch(f'{module}.mcp_with_update_user', side_effect=lambda data: data), \
                    patch(f'{module}.mcp_current_user_id', return_value=1), \
                    patch(f'{module}.ApiCaseAggregateMutationService.mutate',
                          side_effect=lambda *a, **kw: kw['operation'](None)), \
                    patch(f'{module}.ApiCaseParameterMutationService.create', return_value={'id': 2}) as create:
                steps.return_value.get.return_value = SimpleNamespace(case_id=1)
                result = self.registry.tools['create_api_case_scenario'](1, 'Example', is_test_point=flag)
                self.assertTrue(result['success'])
                self.assertIs(create.call_args.args[0]['is_test_point'], flag)

    def test_complete_case_checks_every_scenario_before_creating_assets(self):
        tool = self.registry.tools['create_complete_api_case']
        for scenes in ([], [{}], [{'is_test_point': None}], [{'is_test_point': 0}],
                       [{'is_test_point': 'false'}], [{'is_test_point': True}, {}]):
            with self.subTest(scenes=scenes), patch(
                    'src.interfaces.mcp.tools.api.case_tools.complete.ApiCaseMutationService.create') as create:
                with self.assertRaisesMessage(AutoApiError, 'is_test_point 必须显式传入布尔值'):
                    tool(1, 1, 'Example', {'api_info_id': 1}, scenes)
                create.assert_not_called()

    def test_partial_updates_preserve_omission_but_reject_new_null(self):
        ApiCaseParameterValidationService.require_test_point_selection({'name': 'Example'}, required=False)
        for flag in (True, False):
            ApiCaseParameterValidationService.require_test_point_selection({'is_test_point': flag}, required=False)
        with patch('src.interfaces.mcp.tools.api.scenario.ApiQuerySelector.api_case_detailed_parameter') as query:
            with self.assertRaisesMessage(AutoApiError, 'is_test_point 必须显式传入布尔值'):
                self.registry.tools['update_api_case_scenario'](1, {'is_test_point': None})
            query.assert_not_called()

    def test_added_step_passes_flag_to_default_scenario(self):
        from src.interfaces.mcp.tools.api.helper_parts.execution import _create_case_step
        module = 'src.interfaces.mcp.tools.api.helper_parts.execution'
        with patch(f'{module}.ApiCaseStepService.create_step_with_default_parameter') as create:
            create.return_value = SimpleNamespace(step=SimpleNamespace(id=1),
                                                  parameter=SimpleNamespace(id=2), api_info_revision_id=3)
            _create_case_step(1, 1, 0, is_test_point=False, record_config=False, operator_id=1)
            self.assertIs(create.call_args.kwargs['is_test_point'], False)

    def test_step_service_defaults_off_and_preserves_explicit_selection(self):
        from src.apps.auto_api.services.api_case.step import ApiCaseStepService
        module = 'src.apps.auto_api.services.api_case.step'
        api = SimpleNamespace(name='Example', params=None, body_config=None, sse_config=None)
        for arguments, expected in (({}, False), ({'is_test_point': True}, True),
                                    ({'is_test_point': False}, False)):
            with self.subTest(arguments=arguments), \
                    patch.object(ApiCaseStepService, 'validate_project'), \
                    patch.object(ApiCaseStepService, 'resolve_api_runtime', return_value=(api, 1)), \
                    patch(f'{module}.ApiCaseDetailed.objects.create', return_value=SimpleNamespace(id=1)), \
                    patch(f'{module}.ApiCaseDetailedParameter.objects.create', return_value=SimpleNamespace(id=2)) as create:
                ApiCaseStepService.create_step_with_default_parameter.__wrapped__(
                    ApiCaseStepService, case_id=1, api_info_id=1, case_sort=0, **arguments,
                )
                self.assertIs(create.call_args.kwargs['is_test_point'], expected)
