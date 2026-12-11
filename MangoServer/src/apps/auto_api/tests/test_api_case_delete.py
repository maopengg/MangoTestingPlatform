from django.test import SimpleTestCase

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.models import ApiCase, ApiCaseExecutionTrace, ApiCaseRelease
from src.apps.auto_api.tests import test_case_resource_deletion as fixtures


class ApiCaseDeleteTests(SimpleTestCase):
    setUp = fixtures.CaseResourceDeletionTests.setUp
    restore_connection = fixtures.CaseResourceDeletionTests.restore_connection
    trace = fixtures.CaseResourceDeletionTests.trace
    publish = fixtures.CaseResourceDeletionTests.publish
    report_detail = fixtures.CaseResourceDeletionTests.report_detail

    def test_delete_keeps_finished_report_and_removes_the_trace(self):
        self.publish()
        detail = self.report_detail(status=0)
        case_id, trace_id = self.case.id, self.execution.id
        self.case.delete()
        detail.refresh_from_db()
        self.assertIsNone(detail.api_case_release_id)
        self.assertEqual(detail.case_id, case_id)
        self.assertFalse(ApiCaseExecutionTrace.objects.filter(pk=trace_id).exists())
        self.assertFalse(ApiCase.objects.filter(pk=case_id).exists())

    def test_running_trace_keeps_the_case(self):
        self.execution.status = 3
        self.execution.save(update_fields=['status'])
        with self.assertRaises(AutoApiError):
            self.case.delete()
        self.assertTrue(ApiCase.objects.filter(pk=self.case.id).exists())

    def test_unreferenced_case_and_attached_configuration_are_physically_deleted(self):
        case_id = self.case.id
        self.case.delete()
        self.assertFalse(ApiCase.objects.filter(pk=case_id).exists())
        self.assertFalse(ApiCaseRelease.objects.filter(api_case_id=case_id).exists())
