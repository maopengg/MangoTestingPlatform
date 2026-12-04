from types import SimpleNamespace as N
from unittest.mock import Mock, patch

from django.test import SimpleTestCase
from mangotools.enums import TaskEnum

from src.apps.auto_api.exceptions import TestSuiteStopped
from src.apps.auto_api.services.execution.base.case_base import CaseBase
from src.apps.auto_api.tests.test_api_case_recovery import ApiCaseRecoveryTests
from src.apps.data_factory.exceptions import DataFactoryError, DATASOURCE_SETTLEMENT_FAILED
from src.apps.data_factory.services.governance.infrastructure import DatasourceInfrastructureService as Infrastructure


class AuxiliaryCleanupOutcomeTests(SimpleTestCase):
    def runtime(self, outcome=None):
        helper = ApiCaseRecoveryTests('test_success_runs_recovery_only_after_main')
        runtime = helper.lifecycle_runtime([helper.step(1)], {1: outcome} if outcome else None)
        runtime.api_case_result.infrastructure_blocked = False
        base = CaseBase.__new__(CaseBase)
        base.api_case, base.test_setup, base.test_env = runtime.api_case, runtime.test_setup, runtime.test_env
        base.case_data_factory = Mock()
        runtime.case_base = base
        base.case_front_main = Mock()
        return runtime, base

    def test_business_success_survives_factory_timeout_and_unknown_operation(self):
        runtime, base = self.runtime()
        def fail():
            error = DataFactoryError(DATASOURCE_SETTLEMENT_FAILED)
            Infrastructure.capture(error, result_unknown=True)
            raise error
        base.case_data_factory.cleanup.side_effect = fail
        result = runtime.test_case()
        self.assertEqual(result.status, TaskEnum.SUCCESS.value)
        self.assertIsNone(result.error_message)
        self.assertFalse(result.infrastructure_blocked)
        self.assertTrue(result.execution_finalized)
        runtime.trace_recorder.finish_trace.assert_called_once()
        base.case_data_factory.cleanup.assert_called_once()

    def test_business_assertion_failure_is_not_turned_into_success(self):
        runtime, base = self.runtime((TaskEnum.FAIL.value, '原业务断言失败'))
        base.case_data_factory.cleanup.side_effect = RuntimeError('AUTO_CLEANUP')
        result = runtime.test_case()
        self.assertEqual(result.status, TaskEnum.FAIL.value)
        self.assertIn('主流程失败', result.error_message)
        self.assertNotIn('AUTO_CLEANUP', result.error_message)

    def test_report_receives_business_pass_without_new_cleanup_status_fields(self):
        from src.apps.auto_api.schemas.execution import ApiCaseExecutionResult
        runtime, base = self.runtime()
        runtime.test_suite, runtime.test_suite_details = 12, 13
        runtime.raise_if_report_stopped = Mock()
        runtime.case_detailed = Mock(return_value=None)
        runtime.api_case_result = ApiCaseExecutionResult(id=847, name='AUTO_CASE', project_product_name='AUTO_PRODUCT',
            status=TaskEnum.PROCEED.value, test_env=1, user_id=4)
        base.case_data_factory.cleanup.side_effect = RuntimeError('AUTO_CLEANUP')
        with patch('src.apps.auto_api.services.execution.cases.test_case_parts.execution.UpdateTestSuite.update_test_suite_details') as save:
            result = runtime.test_case()
        payload = save.call_args.args[0]
        self.assertEqual(payload.status, TaskEnum.SUCCESS.value)
        self.assertIsNone(payload.error_message)
        self.assertTrue(result.execution_finalized)
        self.assertFalse(result.infrastructure_blocked)

    def test_one_hundred_independent_cleanup_failures_do_not_poison_other_case_scopes(self):
        from concurrent.futures import ThreadPoolExecutor
        def run(_):
            with Infrastructure.scope():
                with Infrastructure.maintenance_scope():
                    Infrastructure.capture(DataFactoryError(DATASOURCE_SETTLEMENT_FAILED))
                    self.assertTrue(Infrastructure.current())
                return Infrastructure.current()
        with ThreadPoolExecutor(max_workers=10) as pool:
            self.assertEqual(list(pool.map(run, range(100))), [[] for _ in range(100)])

    def test_business_posterior_is_not_reclassified_as_auxiliary_cleanup(self):
        runtime, base = self.runtime()
        base.api_case.posterior_sql = [{'value': 'AUTO_CHECK'}]
        base._CaseBase__posterior_sql = Mock(side_effect=RuntimeError('业务零残留断言失败'))
        result = runtime.test_case()
        self.assertEqual(result.status, TaskEnum.FAIL.value)
        self.assertIn('业务零残留断言失败', result.error_message)
        base.case_data_factory.cleanup.assert_called_once()

    def test_front_failure_and_stopped_execution_never_become_pass(self):
        runtime, base = self.runtime()
        base.case_front_main.side_effect = DataFactoryError(DATASOURCE_SETTLEMENT_FAILED)
        result = runtime.test_case()
        self.assertNotEqual(result.status, TaskEnum.SUCCESS.value)
        self.assertTrue(result.infrastructure_blocked)

    def test_cleanup_scope_preserves_prior_business_infrastructure_issue(self):
        runtime, base = self.runtime()
        with Infrastructure.scope():
            Infrastructure.capture(DataFactoryError(DATASOURCE_SETTLEMENT_FAILED))
            before = Infrastructure.current()
            base.cleanup_factory()
            self.assertEqual(Infrastructure.current(), before)

    def test_factory_cleanup_preserves_stop_signal(self):
        _, base = self.runtime()
        base.case_data_factory.cleanup.side_effect = TestSuiteStopped()
        with self.assertRaises(TestSuiteStopped):
            base.cleanup_factory()

    def test_api_resource_cleanup_failure_keeps_business_result_and_audit_evidence(self):
        from src.apps.auto_api.services.execution.cases.test_case_parts.execution import ApiTestCaseExecutionMixin
        for status in (TaskEnum.SUCCESS.value, TaskEnum.FAIL.value, TaskEnum.STOPPED.value):
            runtime = N(resource_cleanup_manager=Mock(), api_case_result=N(
                status=status, error_message='原结果', resource_cleanup_results=[]))
            runtime.resource_cleanup_manager.trace.id = 3
            def fail():
                error = DataFactoryError(DATASOURCE_SETTLEMENT_FAILED)
                Infrastructure.capture(error)
                raise error
            runtime.resource_cleanup_manager.cleanup.side_effect = fail
            with patch('src.apps.auto_api.selectors.resource_cleanup.ApiResourceCleanupSelector.trace_summary',
                       return_value=[{'id': 5, 'status': 'failed'}]), Infrastructure.scope():
                ApiTestCaseExecutionMixin.run_resource_cleanup(runtime)
                self.assertFalse(Infrastructure.current())
            self.assertEqual(runtime.api_case_result.status, status)
            self.assertEqual(runtime.api_case_result.error_message, '原结果')
            self.assertEqual(runtime.api_case_result.resource_cleanup_results[0]['status'], 'failed')
