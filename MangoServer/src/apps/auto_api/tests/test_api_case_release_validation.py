from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from src.apps.auto_api.enums.execution_trace import ApiCaseTraceStatus
from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.models import ApiCaseRelease
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService as Service


class ApiCaseReleaseValidationTests(SimpleTestCase):
    def test_approval_requires_successful_evidence_for_exact_candidate(self):
        for evidence in (None, SimpleNamespace(status=ApiCaseTraceStatus.FAIL)):
            candidate = Mock(id=31)
            with self.subTest(evidence=evidence), patch.object(Service, 'lock_case'), \
                    patch.object(Service, 'verify_product_owner'), \
                    patch.object(Service, 'single', return_value=candidate), \
                    patch.object(Service, 'latest_validation_trace', return_value=evidence) as trace, \
                    patch.object(ApiCaseRelease.objects, 'filter') as writes:
                with self.assertRaises(AutoApiError):
                    Service.approve_prepublication.__wrapped__(Service, 17, operator_id=9)
                trace.assert_called_once_with(17, 31)
                candidate.save.assert_not_called()
                writes.assert_not_called()

    def test_approval_preserves_release_id_and_allocates_next_version(self):
        candidate = Mock(id=31)
        case = SimpleNamespace(project_product_id=4)
        with patch.object(Service, 'lock_case', return_value=case), \
                patch.object(Service, 'verify_product_owner'), \
                patch.object(Service, 'single', return_value=candidate), \
                patch.object(Service, 'latest_validation_trace',
                    return_value=SimpleNamespace(status=ApiCaseTraceStatus.SUCCESS)), \
                patch.object(Service, 'touch'), patch.object(Service, 'sync_publication_todos'), \
                patch.object(ApiCaseRelease.objects, 'filter') as versions:
            versions.return_value.aggregate.return_value = {'n': 4}
            result = Service.approve_prepublication.__wrapped__(Service, 17, operator_id=9)
        self.assertIs(result, candidate)
        self.assertEqual(result.id, 31)
        self.assertEqual(result.version_no, 5)
        self.assertEqual(result.status, 'published')
        self.assertEqual(result.published_by_id, 9)
        versions.return_value.update.assert_called_once_with(status='deprecated')

    def test_missing_or_cross_product_headers_are_rejected_before_freezing_steps(self):
        version = SimpleNamespace(front_headers=[999], api_case=SimpleNamespace(project_product_id=4), steps=Mock())
        with patch('src.apps.auto_api.services.api_case.version.ApiHeaders.objects') as headers:
            headers.filter.return_value.values_list.return_value = []
            with self.assertRaises(AutoApiError):
                Service.freeze_dependencies(version)
        version.steps.select_related.assert_not_called()

    def test_header_configuration_accepts_only_positive_integer_id_lists(self):
        for invalid in ({}, ['1'], [True], [0], [-1], None):
            with self.subTest(value=invalid), self.assertRaises(AutoApiError):
                Service.validate_header_ids(invalid, 4)
