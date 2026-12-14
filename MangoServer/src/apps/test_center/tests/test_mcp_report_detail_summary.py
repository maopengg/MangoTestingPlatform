from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from src.apps.test_center.api.serializers.test_suite import TestSuiteSerializersC
from src.apps.test_center.models import TestSuite
from src.interfaces.mcp.tools.report import test_report


class McpReportDetailSummaryTests(SimpleTestCase):
    def setUp(self):
        self.tools = {}
        def tool(*args, **kwargs):
            def register(function):
                self.tools[function.__name__] = function
                return function
            return register
        test_report.register_test_report_tools(SimpleNamespace(tool=tool))

    def test_report_preload_does_not_sort_execution_summary_rows(self):
        queryset = test_report.prepare_test_suite_queryset(TestSuite.objects.all())
        summary_prefetch = next(
            prefetch for prefetch in queryset._prefetch_related_lookups
            if getattr(prefetch, 'to_attr', None) == '_execution_summary_rows'
        )
        self.assertTrue(queryset.ordered)
        self.assertFalse(summary_prefetch.queryset.ordered)

    def test_detail_preloads_rows_before_summary_serialization(self):
        for details, expected in (([], 0), ([SimpleNamespace(id=1, type=1, status=1,
                case_sum=2, success=2, fail=0, warning=0, is_excluded=False,
                summary_data={'meta': {'api_count_by_scenario': True}})], 2)):
            with self.subTest(expected=expected):
                report = SimpleNamespace(retained_summary=None)
                queryset = Mock()
                prepared = Mock()
                prepared.first.return_value = report
                def prepare(rows):
                    self.assertIs(rows, queryset.filter.return_value)
                    report._execution_summary_rows = details
                    return prepared
                def present(item):
                    return {'execution_summary': TestSuiteSerializersC.get_execution_summary(item)}
                with patch.object(test_report.TestCenterQuerySelector, 'test_suite', return_value=queryset), \
                        patch.object(test_report, 'prepare_test_suite_queryset', side_effect=prepare) as preload, \
                        patch.object(test_report, '_format_report', side_effect=present):
                    result = self.tools['get_test_report_detail'](42)
                self.assertTrue(result['success'])
                self.assertEqual(result['data']['execution_summary']['total'], expected)
                self.assertEqual(result['data']['execution_summary']['success'], expected)
                preload.assert_called_once()
                queryset.filter.assert_called_once_with(id=42)

    def test_missing_report_does_not_invent_counts(self):
        with patch.object(test_report.TestCenterQuerySelector, 'test_suite'), \
                patch.object(test_report, 'prepare_test_suite_queryset') as prepared, \
                patch.object(test_report, '_format_report') as present:
            prepared.return_value.first.return_value = None
            result = self.tools['get_test_report_detail'](42)
        self.assertFalse(result['success'])
        present.assert_not_called()
