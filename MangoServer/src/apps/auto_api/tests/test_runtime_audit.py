from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from mangotools.enums import TaskEnum

from src.apps.auto_api.models import ApiCase, ApiCaseDetailed, ApiCaseDetailedParameter
from src.apps.auto_api.services.execution.cases.test_case import TestCase as ApiRuntimeTestCase


class ApiCaseRuntimeAuditTests(SimpleTestCase):
    def test_runtime_status_changes_never_write_configuration_tables(self):
        runtime = object.__new__(ApiRuntimeTestCase)
        with patch.object(ApiCase.objects, 'filter') as cases, \
                patch.object(ApiCaseDetailed.objects, 'filter') as steps, \
                patch.object(ApiCaseDetailedParameter.objects, 'filter') as scenarios:
            for status in TaskEnum:
                with self.subTest(status=status):
                    runtime.update_test_case(12, status.value)
                    runtime.save_case_detailed_runtime_state(
                        SimpleNamespace(id=23, status=status.value, error_message=None))
                    runtime.update_test_case_detailed_parameter(
                        23, SimpleNamespace(status=status.value, execution_context=None))
            cases.assert_not_called()
            steps.assert_not_called()
            scenarios.assert_not_called()

    def test_result_context_still_collects_runtime_cache_keys(self):
        from unittest.mock import Mock
        runtime = object.__new__(ApiRuntimeTestCase)
        runtime.test_setup = Mock()
        runtime.test_setup.product_cache_keys.return_value = ['runtime-key']
        context = SimpleNamespace(product_cache_keys=[])
        runtime.update_test_case_detailed_parameter(23, SimpleNamespace(execution_context=context))
        self.assertEqual(context.product_cache_keys, ['runtime-key'])
