from unittest.mock import patch

from django.test import SimpleTestCase

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService
from src.apps.auto_api.services.api_case.mutation_io import ApiCaseMutationService
from src.apps.auto_api.tests import test_case_publication_lifecycle as fixtures
from src.common.database import ModelMutationValidationError


class ApiCaseDetailedErrorTests(SimpleTestCase):
    @patch('src.apps.auto_api.services.api_case.version.ApiCase.objects.select_for_update')
    def test_missing_case_is_reported_as_domain_error(self, locked):
        locked.return_value.filter.return_value.first.return_value = None
        with self.assertRaisesMessage(AutoApiError, 'Case ID：999999'):
            ApiCaseVersionService.lock_case(999999)


class ApiCaseCrudErrorTests(SimpleTestCase):
    setUp = fixtures.ApiCasePublicationLifecycleTests.setUp
    restore_connection = fixtures.ApiCasePublicationLifecycleTests.restore_connection

    def test_create_converts_model_validation_to_domain_error(self):
        with patch('src.apps.auto_api.services.api_case.mutation_io.save_model',
                   side_effect=ModelMutationValidationError({'name': ['required']})), \
                patch('src.apps.auto_api.services.api_case.mutation_io.ProductModuleService.validate_crud_binding'):
            with self.assertRaises(AutoApiError):
                ApiCaseMutationService.create({'name': '', 'project_product': self.product.id,
                    'module': self.case.module_id, 'case_people': self.case.case_people_id})

    def test_update_converts_model_validation_without_changing_case(self):
        with patch('src.apps.auto_api.services.api_case.mutation_io.save_model',
                   side_effect=ModelMutationValidationError({'name': ['required']})):
            with self.assertRaises(AutoApiError):
                ApiCaseMutationService.update(self.case.id, {'name': '',
                    'expected_update_time': self.case.update_time.isoformat()})
        self.case.refresh_from_db()
        self.assertEqual(self.case.name, '版本隔离用例')
