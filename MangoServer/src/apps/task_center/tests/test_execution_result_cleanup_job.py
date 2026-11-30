from unittest.mock import patch

from django.test import SimpleTestCase

from src.apps.task_center.services.scheduling.fire import ScheduleFireService
from src.apps.task_center.services.scheduling.system_job import SystemJobService
from src.apps.test_center.services.diagnostics.diagnostic_markdown import DiagnosticMarkdownService
from src.apps.test_center.services.reporting.test_suite.api_report_export import ApiReportExportService
from src.apps.test_center.services.results.execution_result import ExecutionResultService
from src.apps.test_center.services.storage.execution_artifact import ExecutionArtifactService
from src.processes.scheduler.runner import ScheduleRunner
from src.processes.scheduler.system_jobs import SchedulerSystemJobService


class ExecutionResultCleanupJobTests(SimpleTestCase):
    def test_fire_status_reports_partial_failures_and_preserves_counts_by_stage(self):
        job = SystemJobService.get_job('clean_execution_result_data')
        self.assertEqual(job.cron, '10 0 * * *')
        base = {'retention_days': 60, 'updated_count': 3, 'linked_deleted_file_count': 2, 'deleted_file_count': 1}
        with patch.object(ExecutionResultService, 'cleanup_expired') as cleanup, \
                patch.object(DiagnosticMarkdownService, 'cleanup_expired', return_value={}) as diagnostic, \
                patch.object(ExecutionArtifactService, 'cleanup_expired', return_value={}) as ui, \
                patch.object(ExecutionArtifactService, 'cleanup_perf_captures', return_value={}) as perf, \
                patch.object(ApiReportExportService, 'cleanup_expired_files', return_value={}) as exports, \
                patch.object(ScheduleFireService, 'mark_failed') as failed, \
                patch.object(ScheduleFireService, 'mark_success') as success:
            runner = ScheduleRunner(node_name='node')
            for flags, expected in (
                ({'linked_failed_file_count': 1}, '执行结果关联文件删除失败 1 次'),
                ({'failed_file_count': 2}, '历史执行结果文件删除失败 2 次'),
                ({'storage_scan_failed': True}, '历史执行结果文件扫描失败'),
                ({}, None),
            ):
                with self.subTest(flags=flags):
                    failed.reset_mock()
                    success.reset_mock()
                    cleanup.return_value = {**base, **flags}
                    runner._execute_system_job(job.key, 1, lambda: (
                        SchedulerSystemJobService.clean_execution_result_data.__wrapped__(SchedulerSystemJobService)
                    ))
                    if expected:
                        failed.assert_called_once_with(
                            1, '执行结果清理未完成：' + expected, 'node',
                            extra_data={**base, **flags, 'incomplete_reason': '执行结果清理未完成：' + expected},
                        )
                        success.assert_not_called()
                    else:
                        success.assert_called_once_with(1, 'node', extra_data=base)
                        failed.assert_not_called()
            self.assertEqual([diagnostic.call_count, ui.call_count, perf.call_count, exports.call_count], [4] * 4)
