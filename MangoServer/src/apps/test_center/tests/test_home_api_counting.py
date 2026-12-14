from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase
from django.db.backends.sqlite3.base import DatabaseWrapper
from django.db.models.query import QuerySet
from mangotools.enums import TaskEnum

from src.apps.auto_api.models import ApiCase, ApiCaseDetailedParameter
from src.apps.auto_pytest.models import PytestCase
from src.apps.auto_ui.models import UiCase
from src.apps.test_center.api.views.index import IndexViews
from src.apps.test_center.enums import TestCaseTypeEnum
from src.apps.test_center.models import Project, TestSuite, TestSuiteDetails
from src.apps.test_center.selectors.statistics import ReportStatisticsSelector
from src.apps.test_center.services.reporting.api_counting import ApiReportCountingService as Counting
from src.apps.test_center.services.reporting.test_suite.summary import TestSuiteSummaryService as Summary


class HomeApiCountingTests(SimpleTestCase):
    def rows(self):
        rows = [
            {'type': TestCaseTypeEnum.API.value, 'case_sum': 4, 'status': TaskEnum.FAIL.value,
             'success': 3, 'fail': 1, 'warning': 0, 'create_time': datetime(2026, 11, 16)},
            {'type': TestCaseTypeEnum.API.value, 'case_sum': 4, 'status': TaskEnum.SUCCESS.value,
             'success': 4, 'fail': 0, 'warning': 0, 'create_time': datetime(2026, 11, 16)},
            {'type': TestCaseTypeEnum.UI.value, 'case_sum': 2, 'status': TaskEnum.SUCCESS.value,
             'success': 2, 'fail': 0, 'warning': 0, 'create_time': datetime(2026, 11, 16)},
        ]
        for row in rows:
            if row['type'] == TestCaseTypeEnum.API.value:
                row.update(statistics_counting_version=2, statistics_test_point_count=4,
                           statistics_test_point_counter={key: row[key] for key in ('success', 'fail', 'warning')})
        return rows

    def test_history_projection_changes_totals_and_rates_without_mutating_report_rows(self):
        original = self.rows()
        scenes = Summary.execution_status_counts_from_rows(Counting.statistics_rows(original, True))
        cases = Summary.execution_status_counts_from_rows(Counting.statistics_rows(original, False))
        self.assertEqual((sum(scenes.values()), scenes['success'], scenes['fail']), (10, 9, 1))
        self.assertEqual((sum(cases.values()), cases['success'], cases['fail']), (4, 3, 1))
        self.assertEqual(original[0]['case_sum'], 4)
        self.assertEqual(original[0]['success'], 3)

    def test_case_report_can_expand_back_to_test_points_from_small_counter_snapshot(self):
        row = {**self.rows()[0], 'case_sum': 1, 'success': 0, 'fail': 1,
               'statistics_api_mode': False, 'statistics_scene_count': 4,
               'statistics_scene_counter': {'success': 3, 'fail': 1, 'warning': 0}}
        projected = next(Counting.statistics_rows([row], True))
        self.assertEqual((projected['case_sum'], projected['success'], projected['fail']), (4, 3, 1))

    def test_legacy_case_report_without_test_point_evidence_is_not_projected(self):
        row = {**self.rows()[0], 'case_sum': 1, 'statistics_api_mode': False,
               'statistics_legacy_children': [{'status': 1}] * 3 + [{'status': 0}]}
        for key in ('statistics_counting_version', 'statistics_test_point_count', 'statistics_test_point_counter'):
            row.pop(key)
        projected = next(Counting.statistics_rows([row], True))
        self.assertEqual((projected['case_sum'], projected['success'], projected['fail']), (1, 0, 1))
        row['statistics_legacy_children'] = None
        self.assertEqual(next(Counting.statistics_rows([row], True))['case_sum'], 1)
        row.update(status=TaskEnum.SUCCESS.value, success=1, fail=0)
        projected = next(Counting.statistics_rows([row], True))
        self.assertEqual((projected['case_sum'], projected['success'], projected['fail']), (1, 1, 0))

    def test_case_mode_does_not_count_partial_success_as_a_completed_case(self):
        for status, expected in ((TaskEnum.PROCEED.value, 'proceed'), (TaskEnum.STAY_BEGIN.value, 'stay_begin'),
                                 (TaskEnum.INFRASTRUCTURE_BLOCKED.value, 'fail')):
            row = {**self.rows()[0], 'status': status, 'fail': 0}
            counts = Summary.execution_status_counts_from_rows(Counting.statistics_rows([row], False))
            self.assertEqual(counts[expected], 1)
            self.assertEqual(counts['success'], 0)

    def test_selector_streams_counts_without_result_files_or_full_summary_json(self):
        captured = []
        with patch.object(QuerySet, 'iterator', autospec=True, side_effect=lambda qs, **kwargs: captured.append((qs, kwargs)) or iter(())):
            list(ReportStatisticsSelector.rows(TestSuiteDetails.objects.all(), ('type', 'case_sum'), True))
        qs, options = captured[0]
        self.assertEqual(options['chunk_size'], 2000)
        self.assertNotIn('summary_data', qs.query.values_select)
        connection = DatabaseWrapper({'NAME': ':memory:'}, alias='statistics-compile-only')
        sql, params = qs.query.get_compiler(connection=connection).as_sql()
        self.assertNotIn('children', str(params))
        self.assertTrue(any('api_test_point_counter' in str(value) for value in params))

    def test_statistics_queries_keep_filters_and_skip_default_sort(self):
        queryset = TestSuiteDetails.objects.filter(create_time__gte=datetime(2026, 11, 16), project_product_id=7)
        connection = DatabaseWrapper({'NAME': ':memory:'}, alias='statistics-compile-only')
        for by_scenario in (False, True):
            with self.subTest(by_scenario=by_scenario), patch.object(QuerySet, 'iterator', autospec=True) as iterator:
                ReportStatisticsSelector.rows(queryset, ('type', 'case_sum'), by_scenario)
                selected = iterator.call_args.args[0]
                sql, params = selected.query.get_compiler(connection=connection).as_sql()
                self.assertNotIn('ORDER BY', sql)
                self.assertIn('"create_time" >= %s', sql)
                self.assertIn('"project_product_id" = %s', sql)
                self.assertEqual(params[-1], 7)

    def test_weekly_and_seven_day_endpoints_use_current_mode_and_separate_cached_results(self):
        request = SimpleNamespace(user=SimpleNamespace(user_obj=SimpleNamespace(id=7)), query_params={})
        cached = {}
        mode = {'value': False}
        with patch('src.apps.system.services.configuration.system_config.SystemConfigService.get', side_effect=lambda *a, **kw: mode['value']), \
                patch('src.apps.system.services.configuration.system_config.SystemConfigService.get_ranged_int', return_value=60), \
                patch.object(IndexViews, '_allowed_product_ids', return_value=None), \
                patch.object(IndexViews, '_current_date', return_value=date(2026, 11, 16)), \
                patch.object(ReportStatisticsSelector, 'rows', side_effect=lambda *a: iter(self.rows())), \
                patch('src.apps.test_center.api.views.index.cache.get', side_effect=cached.get), \
                patch('src.apps.test_center.api.views.index.cache.set', side_effect=lambda key, value, timeout: cached.update({key: value})):
            cases = IndexViews().case_result_week_sum(request).data['data']
            self.assertEqual((sum(cases['api_count']), cases['api_label']), (2, 'API用例'))
            self.assertEqual(cases['pass_rate'], [None] * 27 + [75.0])
            self.assertEqual(cases['periods'][0], {'start_date': '2026-10-20', 'end_date': '2026-10-20'})
            self.assertEqual(cases['periods'][-1], {'start_date': '2026-11-16', 'end_date': '2026-11-16'})
            counts = IndexViews().case_run_sum(request).data['data']
            self.assertEqual((counts['total'], counts['final_pass_rate']), (4, 75.0))
            mode['value'] = True
            scenes = IndexViews().case_result_week_sum(request).data['data']
            self.assertEqual((sum(scenes['api_count']), scenes['api_label']), (8, 'API用例'))
            self.assertEqual(scenes['pass_rate'], [None] * 27 + [90.0])
            counts = IndexViews().case_run_sum(request).data['data']
            self.assertEqual((counts['total'], counts['final_pass_rate']), (10, 90.0))
            self.assertEqual(len(cached), 4)
            request.query_params['weeks'] = '12'
            full = IndexViews().case_result_week_sum(request).data['data']
            self.assertEqual(len(full['periods']), 12)
            self.assertEqual(full['pass_rate'], [None] * 11 + [90.0])
            self.assertEqual(full['periods'][-2], {'start_date': '2026-11-09', 'end_date': '2026-11-15'})
            self.assertEqual(len(cached), 5)

    def test_weekly_trend_does_not_count_unfinished_runs_as_completed(self):
        request = SimpleNamespace(query_params={})
        rows = [
            {**self.rows()[0], 'status': TaskEnum.PROCEED.value, 'success': 0, 'fail': 0},
            {**self.rows()[1], 'status': TaskEnum.STAY_BEGIN.value, 'success': 0, 'fail': 0},
        ]
        with patch.object(IndexViews, '_api_statistics_mode', return_value=False), \
                patch.object(IndexViews, '_allowed_product_ids', return_value=None), \
                patch.object(IndexViews, '_current_date', return_value=date(2026, 11, 16)), \
                patch.object(IndexViews, '_cached_success', side_effect=lambda _req, _key, _msg, build: build()), \
                patch.object(ReportStatisticsSelector, 'rows', return_value=rows):
            trend = IndexViews().case_result_week_sum(request)
        self.assertEqual(trend['api_count'], [0] * 28)
        self.assertEqual(trend['pass_rate'], [None] * 28)

    def test_daily_trend_separates_dates_and_weekly_rate_uses_total_executions(self):
        request = SimpleNamespace(query_params={})
        rows = [
            {**self.rows()[0], 'create_time': datetime(2026, 11, 10)},
            {**self.rows()[1], 'create_time': datetime(2026, 11, 11)},
            {**self.rows()[2], 'create_time': datetime(2026, 11, 11)},
        ]
        with patch.object(IndexViews, '_api_statistics_mode', return_value=True), \
                patch.object(IndexViews, '_allowed_product_ids', return_value=None), \
                patch.object(IndexViews, '_current_date', return_value=date(2026, 11, 16)), \
                patch.object(IndexViews, '_cached_success', side_effect=lambda _req, _key, _msg, build: build()), \
                patch.object(ReportStatisticsSelector, 'rows', return_value=rows):
            daily = IndexViews().case_result_week_sum(request)
            request.query_params['weeks'] = '12'
            weekly = IndexViews().case_result_week_sum(request)
        first_day = daily['labels'].index('11/10')
        self.assertEqual(daily['labels'][first_day:first_day + 2], ['11/10', '11/11'])
        self.assertEqual(daily['pass_rate'][first_day:first_day + 2], [75.0, 100.0])
        self.assertEqual(weekly['api_count'][-2:], [8, 0])
        self.assertEqual(weekly['ui_count'][-2:], [2, 0])
        self.assertEqual(weekly['pass_rate'][-2:], [90.0, None])

    def test_asset_pie_uses_case_table_when_disabled_and_scenario_table_when_enabled(self):
        request = SimpleNamespace()
        values = {UiCase: 2, PytestCase: 3, ApiCase: 5, ApiCaseDetailedParameter: 20}
        for mode, expected in ((False, 5), (True, 20)):
            with self.subTest(mode=mode), \
                    patch('src.apps.system.services.configuration.system_config.SystemConfigService.get', return_value=mode), \
                    patch.object(IndexViews, '_filter_project_product_queryset', side_effect=lambda req, qs, *args: SimpleNamespace(count=lambda: values[qs.model])), \
                    patch('src.apps.test_center.api.views.index.ApiTestPointSelector.total', return_value=20), \
                    patch.object(IndexViews, '_cached_success', side_effect=lambda req, key, msg, builder: builder()):
                result = IndexViews().case_sum(request)
                self.assertEqual(result[1], {'value': expected, 'name': 'API用例'})

    def test_asset_card_uses_current_counting_mode_without_separate_scenario_metric(self):
        request = SimpleNamespace(user=SimpleNamespace(user_obj=SimpleNamespace(id=7)))
        cached = {}
        mode = {'value': False}
        with patch('src.apps.system.services.configuration.system_config.SystemConfigService.get', side_effect=lambda *a, **kw: mode['value']), \
                patch('src.apps.system.services.configuration.system_config.SystemConfigService.get_ranged_int', return_value=60), \
                patch.object(IndexViews, '_allowed_product_ids', return_value=None), \
                patch.object(QuerySet, 'count', return_value=5), \
                patch.object(QuerySet, 'aggregate', side_effect=lambda **fields: dict.fromkeys(fields, 5)) as aggregate, \
                patch('src.apps.test_center.api.views.index.ApiTestPointSelector.total', return_value=20) as total, \
                patch('src.apps.test_center.api.views.index.cache.get', side_effect=cached.get), \
                patch('src.apps.test_center.api.views.index.cache.set', side_effect=lambda key, value, timeout: cached.update({key: value})):
            cases = IndexViews().statistics(request).data['data']
            self.assertEqual(cases['apiStats']['caseCount'], 5)
            self.assertNotIn('scenarioCount', cases['apiStats'])
            total.assert_not_called()
            mode['value'] = True
            points = IndexViews().statistics(request).data['data']
            self.assertEqual(points['apiStats']['caseCount'], 20)
            self.assertNotIn('scenarioCount', points['apiStats'])
            total.assert_called_once()
            self.assertEqual(points['uiStats'], cases['uiStats'])
            self.assertEqual(points['pytestStats'], cases['pytestStats'])
            self.assertEqual(aggregate.call_count, 4)
            self.assertEqual(len(cached), 2)

    def test_home_statistics_share_cache_only_for_matching_product_scope_and_mode(self):
        def request(user_id, scope, mode=False):
            return SimpleNamespace(user=SimpleNamespace(user_obj=SimpleNamespace(id=user_id)),
                                   scope=scope, _api_statistics_by_scenario=mode)

        action = 'statistics_v5'
        with patch.object(IndexViews, '_allowed_product_ids', side_effect=lambda request: request.scope) as resolve:
            first_request = request(1, [7, 2, 7])
            first = IndexViews._index_cache_key(first_request, action)
            self.assertEqual(IndexViews._product_scope(first_request), (2, 7))
            self.assertEqual(resolve.call_count, 1)
            self.assertEqual(first, IndexViews._index_cache_key(request(2, [2, 7]), action))
            for scope, mode in (([7], False), ([], False), (None, False), ([2, 7], True)):
                self.assertNotEqual(first, IndexViews._index_cache_key(request(2, scope, mode), action))
            self.assertNotEqual(
                IndexViews._index_cache_key(first_request, 'activity_level_v3'),
                IndexViews._index_cache_key(request(2, [2, 7]), 'activity_level_v3'),
            )

    def test_project_quality_groups_counts_by_id_and_loads_names_separately(self):
        rows = [
            {'project_product__project_id': 1, 'report_count': 4, 'success_count': 2, 'fail_count': 1, 'warning_count': 0},
            {'project_product__project_id': 2, 'report_count': 5, 'success_count': 0, 'fail_count': 0, 'warning_count': 0},
        ]
        with patch.object(TestSuite.objects, 'filter') as suites, \
                patch.object(Project.objects, 'filter') as projects, \
                patch.object(IndexViews, '_allowed_product_ids', return_value=(7,)), \
                patch.object(IndexViews, '_current_date', return_value=date(2026, 11, 16)), \
                patch.object(IndexViews, '_cached_success', side_effect=lambda _request, _action, _message, build: build()):
            scoped = suites.return_value.filter.return_value
            grouped = scoped.order_by.return_value.values
            grouped.return_value.annotate.return_value = rows
            projects.return_value.order_by.return_value.values_list.return_value = [(1, '项目一'), (2, '项目二')]

            result = IndexViews().project_quality(SimpleNamespace())

        suites.assert_called_once_with(
            tasks_id__isnull=False,
            create_time__gte=IndexViews._day_start(date(2026, 11, 10)),
            create_time__lt=IndexViews._day_start(date(2026, 11, 17)),
        )
        suites.return_value.filter.assert_called_once_with(project_product_id__in=(7,))
        grouped.assert_called_once_with('project_product__project_id')
        projects.assert_called_once_with(id__in=[1, 2])
        self.assertEqual([row['project_id'] for row in result], [2, 1])
        self.assertEqual((result[0]['project_name'], result[0]['other_count'], result[0]['pass_rate']), ('项目二', 5, None))
        self.assertEqual((result[1]['project_name'], result[1]['other_count'], result[1]['pass_rate']), ('项目一', 1, 66.67))

    def test_asset_floor_and_parameter_groups_share_one_aggregate_query(self):
        from src.apps.auto_api.models import ApiCaseRelease
        from src.apps.auto_api.selectors.test_points import ApiTestPointSelector
        cases = MagicMock()
        cases.annotate.return_value.values_list.return_value.iterator.return_value = iter([1, 2, 3])
        selected_releases = MagicMock()
        selected_releases.annotate.return_value.values_list.return_value = [
            (1, [], 0), (2, [{}, {}, {}], 0), (3, [{}, {}], 2),
        ]
        filter_releases = ApiCaseRelease.objects.filter
        with patch.object(ApiCaseRelease.objects, 'filter', side_effect=lambda **fields: (
                selected_releases if 'pk__in' in fields else filter_releases(**fields))):
            self.assertEqual(ApiTestPointSelector.total(cases), 8)
        cases.annotate.assert_called_once()
