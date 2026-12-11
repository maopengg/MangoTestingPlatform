from django.test import SimpleTestCase

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.services.api_case.runtime import ApiCaseRuntimeService
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService as Versions
from src.apps.auto_api.tests import test_case_version as fixtures


class ApiCasePinnedDependencyTests(SimpleTestCase):
    setUp = fixtures.ApiCaseVersionTests.setUp
    setUpDatabase = fixtures.ApiCaseVersionTests.setUpDatabase
    restore_connection = fixtures.ApiCaseVersionTests.restore_connection
    freeze = fixtures.ApiCaseVersionTests.freeze
    token = fixtures.ApiCaseVersionTests.token

    def test_scenario_without_explicit_assertions_can_be_frozen(self):
        frozen = self.freeze()
        self.assertEqual(frozen.steps.get().parameters.get().ass_general, [])

    def test_bound_interface_cannot_be_deleted_in_place_of_embedded_snapshot(self):
        frozen = self.freeze()
        with self.assertRaises(AutoApiError):
            self.api.delete()
        self.assertEqual(frozen.steps.get().api_info_id, self.api.id)

    def test_runtime_keeps_pinned_api_definition_after_current_identity_changes(self):
        frozen = self.freeze()
        self.api.name = '当前接口已改名'
        self.api.save(update_fields=['name'])
        result = ApiCaseRuntimeService.load(frozen.id)
        self.assertEqual(result.steps[0].api_info.url, '/v1/items')
        self.assertEqual(result.api_revision_dependencies[0]['api_info_release_id'], self.revision.id)

    def test_restore_keeps_existing_interface_revision_instead_of_recreating_dependencies(self):
        frozen = self.freeze()
        restored = Versions.checkout_to_editing(self.case.id, frozen.id, operator_id=None,
                                                expected_update_time=self.token())
        self.assertNotEqual(restored.steps.get().id, self.step.id)
        self.assertEqual(restored.steps.get().api_info_release_id, self.revision.id)

    def test_literal_and_runtime_values_are_preserved_without_runtime_resolution(self):
        self.parameter.body_config = {'body': {'credential': '${{credential}}', 'page_token': 'opaque-value'}}
        self.parameter.save(update_fields=['body_config'])
        frozen = self.freeze()
        self.assertEqual(frozen.steps.get().parameters.get().body_config, self.parameter.body_config)
