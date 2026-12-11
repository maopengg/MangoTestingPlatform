from django.test import SimpleTestCase

from src.apps.auto_api.services.api_case.runtime import ApiCaseRuntimeService
from src.apps.auto_api.tests import test_case_version as fixtures


class ApiCaseVersionRuntimeStatusTests(SimpleTestCase):
    setUp = fixtures.ApiCaseVersionTests.setUp
    setUpDatabase = fixtures.ApiCaseVersionTests.setUpDatabase
    restore_connection = fixtures.ApiCaseVersionTests.restore_connection
    freeze = fixtures.ApiCaseVersionTests.freeze

    def test_runtime_progress_is_detached_from_version_configuration(self):
        frozen = self.freeze()
        runtime = ApiCaseRuntimeService.load(frozen.id)
        runtime.steps[0].status = 0
        runtime.steps[0].error_message = 'temporary runtime failure'
        step = frozen.steps.get()
        self.assertNotIn('status', {field.name for field in step._meta.concrete_fields})
        self.assertNotIn('error_message', {field.name for field in step._meta.concrete_fields})
        self.assertEqual(step.execution_config, {})

    def test_frozen_scenario_has_no_persistent_execution_status(self):
        frozen = self.freeze()
        runtime = ApiCaseRuntimeService.load(frozen.id)
        scenario = runtime.parameters_for_step(runtime.steps[0])[0]
        scenario.status = 0
        persistent = frozen.steps.get().parameters.get()
        self.assertNotIn('status', {field.name for field in persistent._meta.concrete_fields})
        self.assertEqual(persistent.body_config, self.parameter.body_config)
