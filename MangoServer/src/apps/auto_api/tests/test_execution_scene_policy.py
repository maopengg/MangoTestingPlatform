from itertools import combinations
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from src.apps.auto_api.enums.case import ApiCaseScenarioTagEnum as Tag
from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.schemas.case_schema import validate_scenario_tag_list
from src.apps.auto_api.schemas.validation import ApiCaseValidationService
from src.apps.auto_api.api.serializers.api_case_mutation import ApiCaseSerializers
from src.apps.auto_ui.api.serializers.ui_case import UiCaseSerializers
from src.apps.auto_pytest.api.serializers.pytest_case_mutation import PytestCaseSerializers
from src.apps.functional_test.api.serializers.case_mutation import ManualTestCaseSerializer
from src.apps.auto_ui.services.assets.asset_mutation import UiAssetMutationService
from src.apps.task_center.exceptions import TaskCenterError
from src.apps.auto_api.services.api_case.scene_rules import ExecutionScenePolicy
from src.apps.task_center.services.selection.case_selection import ScheduledTaskCaseSelectionService as Selection
from src.apps.test_center.enums.environment import EnvironmentEnum
from src.apps.functional_test.services.cases.common import ManualTestValidationService
from src.interfaces.mcp.tools.api.schema import register_schema_tools


class ExecutionScenePolicyTests(SimpleTestCase):
    def setUp(self):
        patcher = patch.object(EnvironmentEnum, 'get_key_list', return_value=list(EnvironmentEnum.default_obj()))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_all_tag_subsets_follow_the_agreed_matrix(self):
        tags = Tag.get_key_list()
        exclusive = {'stability_monitoring', 'temporary_validation', 'performance_test', 'effectiveness_test'}
        for count in range(len(tags) + 1):
            for subset in combinations(tags, count):
                expected = (len(subset) > 1 and bool(set(subset) & exclusive)) or {
                    'production_inspection', 'production_regression'}.issubset(subset)
                self.assertEqual(bool(ExecutionScenePolicy.conflict_message(subset)), bool(expected), subset)

    def test_every_case_serializer_rejects_conflicting_combinations(self):
        tags = [Tag.REGRESSION.value, Tag.TEMPORARY_VALIDATION.value]
        for serializer in (ApiCaseSerializers, UiCaseSerializers, PytestCaseSerializers, ManualTestCaseSerializer):
            with self.subTest(serializer=serializer.__name__), self.assertRaises(AutoApiError):
                serializer().validate_scenario_tags(tags)
        self.assertIsNotNone(ApiCaseValidationService.validate_scenario_tags(tags))

    def test_normalization_deduplicates_and_allows_regular_and_production(self):
        tags = ['routine_regression', 'smoke_verification', 'production_inspection']
        self.assertEqual(validate_scenario_tag_list(tags + tags), tags)
        self.assertIsNone(ApiCaseValidationService.validate_scenario_tags(tags))

    def test_tasks_keep_existing_exclusions_and_environment_rules(self):
        for tags in (['temporary_validation'], ['performance_test'], ['effectiveness_test']):
            with self.subTest(tags=tags), self.assertRaises(TaskCenterError):
                Selection.normalize_execution_scenes(tags)
        with self.assertRaises(TaskCenterError):
            Selection.validate_environments_rule(
                execution_scenes=['routine_regression', 'production_inspection'],
                execution_scope='full_product', test_envs=[EnvironmentEnum.PRO.value])

    def test_existing_task_and_case_matching_are_not_subject_to_new_combination_rules(self):
        tags = ['production_inspection', 'production_regression']
        task = SimpleNamespace(execution_scenes=tags)
        self.assertEqual(Selection.task_execution_scenes(task), tags)
        self.assertEqual(Selection.execution_scenes_for_environment(tags, EnvironmentEnum.PRO.value), tags)
        self.assertTrue(Selection._has_tags(tags, ['production_inspection']))

    def test_ui_mcp_service_rejects_before_any_write_or_lookup(self):
        payload = {'scenario_tags': ['smoke_verification', 'performance_test']}
        with patch('src.apps.auto_ui.services.assets.asset_mutation.UiPersistenceService') as persistence:
            with self.assertRaises(AutoApiError):
                UiAssetMutationService.create_case(payload)
            with self.assertRaises(AutoApiError):
                UiAssetMutationService.update_case(1, payload)
            persistence.create_model.assert_not_called()
            persistence.update_model.assert_not_called()

    def test_import_reports_conflict_without_dropping_tags(self):
        tags = ['routine_regression', 'performance_test']
        data, _, errors = ManualTestValidationService._normalize_case(
            {'title': 'Example case', 'scenario_tags': tags}, 1)
        self.assertEqual(data['scenario_tags'], tags)
        self.assertTrue(any('性能测试' in error for error in errors))

    def test_mcp_schema_exposes_the_same_combination_rules(self):
        registered = {}

        class Registry:
            def tool(self):
                def register(function):
                    registered[function.__name__] = function
                    return function
                return register

        register_schema_tools(Registry())
        with patch.object(EnvironmentEnum, 'obj', return_value=EnvironmentEnum.default_obj()):
            result = registered['get_api_case_schema']()
        self.assertEqual(result['data']['api_case_fields']['scenario_tags']['combination_rules'],
                         ExecutionScenePolicy.constraints())
