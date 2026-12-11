import inspect
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from src.apps.auto_api.models import ApiCase, ApiCaseDetailed, ApiCaseDetailedParameter, ApiCaseRelease
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService as Service
from src.interfaces.mcp.tools.api.case_tools.revision import register_case_revision_tools


class RelationalVersionContractTests(SimpleTestCase):
    def test_configuration_field_counts_and_version_ownership(self):
        self.assertEqual([len(model._meta.concrete_fields) for model in
                          (ApiCase, ApiCaseRelease, ApiCaseDetailed, ApiCaseDetailedParameter)],
                         [13, 18, 7, 27])
        self.assertIs(ApiCaseDetailed._meta.get_field('release').related_model, ApiCaseRelease)
        self.assertIs(ApiCaseDetailedParameter._meta.get_field('case_detailed').related_model, ApiCaseDetailed)
        self.assertIs(ApiCaseDetailedParameter._meta.get_field('headers').default, list)
        self.assertFalse(ApiCaseDetailedParameter._meta.get_field('is_test_point').default)
        self.assertTrue(ApiCaseDetailedParameter._meta.get_field('update_time').auto_now)

    def test_mcp_freeze_contract_has_no_snapshot_summary_or_revision_id(self):
        tools = {}

        def tool():
            def register(function):
                tools[function.__name__] = function
                return function
            return register

        register_case_revision_tools(SimpleNamespace(tool=tool))
        signature = inspect.signature(tools['create_api_case_revision_from_current'])
        self.assertNotIn('summary', signature.parameters)
        self.assertNotIn('revision_id', signature.parameters)
        self.assertIn('expected_update_time', signature.parameters)

    def test_touch_advances_full_precision_without_auto_now_overwrite(self):
        from django.utils import timezone
        from datetime import timedelta

        current = timezone.now()
        case = SimpleNamespace(pk=1, update_time=current, update_user_id=None)
        with patch('src.apps.auto_api.services.api_case.version.timezone.now', return_value=current), \
                patch.object(ApiCase.objects, 'filter') as cases:
            Service.touch(case, 7)
        self.assertEqual(case.update_time, current + timedelta(microseconds=1))
        cases.return_value.update.assert_called_once_with(update_time=case.update_time, update_user_id=7)

    def test_missing_or_stale_optimistic_token_is_rejected(self):
        from django.utils import timezone
        from src.apps.auto_api.exceptions import AutoApiError

        case = SimpleNamespace(update_time=timezone.now())
        for token in (None, '', 'invalid'):
            with self.subTest(token=token), self.assertRaises(AutoApiError):
                Service.check_expected(case, token)
        Service.check_expected(case, case.update_time.isoformat())
