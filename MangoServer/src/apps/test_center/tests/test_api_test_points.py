from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase
from mangotools.enums import TaskEnum

from src.apps.auto_api.models import ApiCaseDetailedParameter
from src.apps.test_center.enums import TestCaseTypeEnum
from src.apps.test_center.services.reporting.api_counting import ApiReportCountingService as Counting
from src.apps.test_center.services.reporting.test_suite.create import TestSuiteCreateService as Create
from src.apps.test_center.services.reporting.test_suite.detail_result import TestSuiteExecutionResultService as Results
from src.apps.test_center.services.reporting.test_suite.summary import TestSuiteSummaryService as Summary
from src.apps.test_center.services.reporting.testcounter import TestCounter


class ApiTestPointTests(SimpleTestCase):
    def detail(self, mode=True, ids=(11, 12), status=TaskEnum.FAIL.value):
        return SimpleNamespace(id=1, type=TestCaseTypeEnum.API.value, status=status,
            case_sum=len(ids) if mode else 1, success=0, fail=0, warning=0, save=Mock(),
            summary_data={'children': None, 'meta': {
                'api_counting_version': 2, 'api_count_by_scenario': mode,
                'api_test_point_ids': list(ids), 'api_test_point_count': len(ids), 'api_scene_count': 4}})

    def test_model_defaults_and_historical_null_markers_are_not_counted(self):
        from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
        self.assertIs(ApiCaseDetailedParameter._meta.get_field('is_test_point').default, False)
        self.assertIs(ApiCaseDetailedParameter().is_test_point, False)
        parameters = [SimpleNamespace(id=i, is_test_point=flag)
                      for i, flag in enumerate((None, False, True))]
        step = SimpleNamespace(parameters=Mock())
        step.parameters.all.return_value = parameters
        version = SimpleNamespace(steps=Mock())
        version.steps.all.return_value = [step]
        self.assertEqual(ApiCaseVersionSelector.point_ids(version), [2])

    def test_rest_null_is_normalized_and_omission_keeps_existing_value(self):
        from src.apps.auto_api.api.serializers.api_case_detailed_parameter_mutation import ApiCaseDetailedParameterSerializers
        for payload, expected in (({'is_test_point': None}, {'is_test_point': False}),
                                  ({'is_test_point': True}, {'is_test_point': True}), ({}, {})):
            serializer = ApiCaseDetailedParameterSerializers(data=payload, partial=True)
            self.assertTrue(serializer.is_valid(), serializer.errors)
            self.assertEqual(serializer.validated_data, expected)

    def test_copy_preserves_flag_and_explicit_null_clears_it(self):
        from src.apps.auto_api.services.api_case.parameter_copy import ApiCaseParameterCopyService
        module = 'src.apps.auto_api.services.api_case.parameter_copy'
        for original, overrides, expected in ((True, {}, True), (False, {}, False),
                                               (True, {'is_test_point': None}, False)):
            source = SimpleNamespace(id=1, name='Example', allow_failure=False,
                                     is_test_point=original, case_detailed=SimpleNamespace(release_id=3, release=SimpleNamespace(api_case_id=2)))
            with patch(f'{module}.ApiCaseDetailedParameter.objects') as objects, \
                    patch(f'{module}.model_to_dict', return_value={'id': 1, 'is_test_point': original}), \
                    patch(f'{module}.ApiCaseAggregateMutationService.mutate',
                          side_effect=lambda *args, **kwargs: kwargs['operation'](None)), \
                    patch(f'{module}.ApiCaseParameterValidationService.validate', side_effect=lambda value: value), \
                    patch(f'{module}.save_model', return_value=SimpleNamespace(id=3)) as save, \
                    patch.object(ApiCaseParameterCopyService, '_copy_data_factory_configs'):
                objects.select_related.return_value.get.return_value = source
                objects.select_for_update.return_value.get.return_value = source
                ApiCaseParameterCopyService.copy(1, overrides, expected_update_time='token')
            self.assertIs(save.call_args.args[1]['is_test_point'], expected)

    def test_parameterized_reports_use_selected_version_not_editing_flags(self):
        from src.apps.task_center.services.execution.add_tasks import AddTasks
        module = 'src.apps.task_center.services.execution.add_tasks'
        version = SimpleNamespace(parametrize=[{'name': 'one'}, {'name': 'two'}], steps=Mock())
        step = SimpleNamespace(parameters=Mock())
        step.parameters.all.return_value = [SimpleNamespace(id=i, is_test_point=i in (11, 12))
                                            for i in (11, 12, 13, 14)]
        version.steps.all.return_value = [step]
        for mode, expected in ((True, 4), (False, 2)):
            add = AddTasks.__new__(AddTasks)
            add.test_suite_id, add.test_env, add.tasks_id, add.api_count_by_scenario = 1, 0, None, mode
            with patch(f'{module}.ApiCase.objects.get',
                       return_value=SimpleNamespace(id=9, name='Example', project_product_id=7)), \
                    patch(f'{module}.ApiCaseVersionSelector.versions') as versions, \
                    patch(f'{module}.ApiCaseVersionService.resolve_release') as resolve, \
                    patch('src.apps.auto_api.services.api_case.dispatch_eligibility.ApiDispatchEligibilityService.lock_case'), \
                    patch('src.apps.test_center.services.reporting.test_suite.unstarted_detail.UnstartedDetailService.invalid',
                          return_value=False), \
                    patch('src.apps.auto_api.selectors.test_points.ApiTestPointSelector.ids',
                          side_effect=AssertionError('不能读取其他版本')), \
                    patch('src.apps.test_center.services.reporting.test_suite.create.TestSuiteDetails.objects.create') as create:
                versions.return_value.get.return_value = version
                add.add_test_suite_details.__wrapped__(add, 9, TestCaseTypeEnum.API, api_case_release_id=3)
            resolve.assert_called_once_with(9, 3)
            self.assertEqual(create.call_count, 2)
            self.assertEqual(sum(call.kwargs['case_sum'] for call in create.call_args_list), expected)
            self.assertTrue(all(call.kwargs['summary_data']['meta']['api_test_point_ids'] == [11, 12]
                                for call in create.call_args_list))

    def test_only_frozen_targets_and_last_attempt_count_without_mutation(self):
        children = [{'parameter_id': 9, 'status': 0}, {'parameter_id': 11, 'status': 0},
                    {'parameter_id': 11, 'status': 1}, {'parameter_id': 12, 'status': 4},
                    {'parameter_id': 13, 'status': 1}]
        original = deepcopy(children)
        detail = self.detail()
        expected = {'success': 1, 'fail': 0, 'warning': 1}
        self.assertEqual(Counting.test_point_counter(detail, children), expected)
        with patch.object(Results, 'get_result_data', return_value=children):
            self.assertEqual(Results.count_normalized_api_result(detail), expected)
            self.assertEqual(TestCounter.res_api(detail), expected)
        self.assertEqual(children, original)

    def test_auxiliary_failure_does_not_fabricate_test_point_failures(self):
        detail = self.detail()
        children = [{'parameter_id': 9, 'status': 0}]
        counter = Counting.test_point_counter(detail, children)
        counts = Summary.execution_status_counts_from_rows([{
            'type': detail.type, 'status': detail.status, 'case_sum': detail.case_sum,
            'summary_data': detail.summary_data, **counter}])
        self.assertEqual(counts['fail'], 0)
        self.assertEqual(counts['not_executed'], 2)
        overall = Summary.effective_summary_from_rows([detail])
        self.assertEqual(Summary.conclusion_status(TaskEnum.PROCEED.value, overall, overall['total']), TaskEnum.FAIL.value)

    def test_no_marked_targets_are_zero_not_one_or_passing(self):
        detail = self.detail(ids=())
        self.assertEqual(Summary.effective_case_sum(detail), 0)
        self.assertEqual(sum(Counting.test_point_counter(detail, [{'parameter_id': 1, 'status': 1}]).values()), 0)
        self.assertEqual(Summary.counter_data_from_rows([{
            'type': detail.type, 'case_sum': 0, 'status': detail.status,
            'summary_data': detail.summary_data}])['case_sum'], 0)

    def test_progress_and_retry_reset_preserve_original_test_point_set(self):
        detail = self.detail(False)
        original = deepcopy(detail.summary_data['meta'])
        Results._save_locked_summary(detail, [{'parameter_id': 11, 'status': 1},
                                             {'parameter_id': 9, 'status': 0}], {'api_test_point_ids': [99]})
        self.assertEqual(detail.summary_data['meta']['api_test_point_ids'], [11, 12])
        self.assertEqual(detail.summary_data['meta']['api_test_point_counter']['success'], 1)
        self.assertEqual(Counting.empty_summary(detail)['meta'], original)

    def test_switch_projection_uses_only_new_frozen_evidence_and_keeps_legacy_reports(self):
        legacy = {'type': TestCaseTypeEnum.API.value, 'status': 1, 'case_sum': 7,
                  'success': 7, 'fail': 0, 'warning': 0}
        original = dict(legacy)
        projected = next(Counting.statistics_rows([legacy], True))
        self.assertEqual(projected['case_sum'], 1)
        self.assertEqual(legacy, original)
        new = {**legacy, 'statistics_counting_version': 2, 'statistics_test_point_count': 2,
               'statistics_test_point_counter': {'success': 1, 'fail': 1, 'warning': 0}}
        self.assertEqual(next(Counting.statistics_rows([new], True))['case_sum'], 2)
        self.assertEqual(next(Counting.statistics_rows([new], False))['case_sum'], 1)
        self.assertTrue(Counting.by_scenario(SimpleNamespace(summary_data=None)))

    def test_report_creation_freezes_targets_in_both_modes_without_changing_dispatch(self):
        for mode, total in ((False, 1), (True, 2)):
            with self.subTest(mode=mode), patch(
                    'src.apps.test_center.services.reporting.test_suite.create.TestSuiteDetails.objects.create',
                    side_effect=lambda **values: SimpleNamespace(**values)):
                detail = Create.create_detail(suite_id=1, case_type=TestCaseTypeEnum.API.value,
                    project_product_id=1, test_env=0, case_id=1, case_name='Example', parametrize=[],
                    status=2, retry=0, case_sum=9, api_case_release_id=3,
                    config_checksum='example', api_count_by_scenario=mode, api_test_point_ids=[11, 12, 11])
            self.assertEqual(detail.case_sum, total)
            self.assertEqual(detail.summary_data['meta']['api_test_point_ids'], [11, 12])
            self.assertEqual(detail.api_case_release_id, 3)

    def test_unmarked_new_report_falls_back_to_case_status_and_retry_keeps_policy(self):
        for mode in (False, True):
            with patch('src.apps.test_center.services.reporting.test_suite.create.TestSuiteDetails.objects.create',
                       side_effect=lambda **values: SimpleNamespace(**values)):
                detail = Create.create_detail(suite_id=1, case_type=TestCaseTypeEnum.API.value,
                    project_product_id=1, test_env=0, case_id=1, case_name='Example', parametrize=[],
                    status=TaskEnum.SUCCESS.value, retry=0, case_sum=5, api_case_release_id=3, config_checksum='example', api_count_by_scenario=mode,
                    api_test_point_ids=[])
            self.assertEqual(detail.case_sum, 1)
            self.assertTrue(Counting.metadata(detail)['api_test_point_fallback'])
            for status, key in ((TaskEnum.SUCCESS.value, 'success'), (TaskEnum.FAIL.value, 'fail'),
                                (TaskEnum.WARNING.value, 'warning')):
                detail.status = status
                counter = Counting.test_point_counter(detail, [{'parameter_id': 9, 'status': 1}])
                self.assertEqual(counter[key], 1)
                self.assertEqual(sum(counter.values()), 1)
                if mode:
                    detail.success, detail.fail, detail.warning = 0, 0, 0
                    summary = Summary.execution_status_counts_from_rows([detail])
                    self.assertEqual(summary[key], 1)
                    self.assertEqual(summary.get('not_executed', 0), 0)
            detail.status = TaskEnum.PROCEED.value
            self.assertEqual(sum(Counting.test_point_counter(detail, []).values()), 0)
            self.assertTrue(Counting.empty_summary(detail)['meta']['api_test_point_fallback'])
