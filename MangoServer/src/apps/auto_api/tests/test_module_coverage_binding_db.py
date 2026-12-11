from django.test import SimpleTestCase

from src.apps.auto_api.models import ApiCaseRelease, ModuleCoverageCase
from src.apps.auto_api.services.coverage.module_coverage import ModuleCoverageService as Service
from src.apps.auto_api.tests import test_case_publication_lifecycle as fixtures
from src.apps.test_center.models import ProductModule


class HistoricalBindingDatabaseTests(SimpleTestCase):
    def setUp(self):
        fixtures.ApiCasePublicationLifecycleTests.setUp(self)
        self.memory.disable_constraint_checking()
    restore_connection = fixtures.ApiCasePublicationLifecycleTests.restore_connection

    def bindings(self):
        consumer = ProductModule.objects.create(project_product=self.product, name='复用模块')
        return [ModuleCoverageCase.objects.create(project_product=self.product, module=consumer,
            repository_key='backend', branch='main', source_key=str(i), source_key_hash=str(i),
            api_case=self.case, api_case_release=self.release, status='completed',
            execution_result='not_executed', first_seen_scan_id=1, last_seen_scan_id=1)
                for i in range(8)]

    def test_all_bound_consumers_accept_only_their_exact_version_result(self):
        rows = self.bindings()
        updated = Service.sync_api_case_execution_result(self.case.id, 1, self.release.id)
        self.assertEqual(updated, 8)
        for row in rows:
            row.refresh_from_db()
            self.assertEqual(row.api_case_release_id, self.release.id)
            self.assertEqual(row.execution_result, 'passed')

    def test_other_version_cannot_overwrite_historical_consumer_result(self):
        rows = self.bindings()
        different = ApiCaseRelease.objects.create(api_case=self.case, status='frozen')
        self.assertEqual(Service.sync_api_case_execution_result(self.case.id, 1, different.id), 0)
        for row in rows:
            row.refresh_from_db()
            self.assertEqual(row.api_case_release_id, self.release.id)
            self.assertEqual(row.execution_result, 'not_executed')

    def test_unbound_editing_execution_cannot_update_pinned_consumers(self):
        self.bindings()
        self.assertEqual(Service.sync_api_case_execution_result(self.case.id, 1, None), 0)
