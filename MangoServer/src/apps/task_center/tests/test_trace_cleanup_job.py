from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.db import OperationalError
from django.test import SimpleTestCase
from django.utils import timezone

from src.apps.auto_api.services.execution_trace.retention import ApiTraceRetentionService as Retention
from src.apps.task_center.services.scheduling.system_job import SystemJobService
from src.apps.task_center.services.scheduling.fire import ScheduleFireService
from src.processes.scheduler.runner import ScheduleRunner
from src.processes.scheduler.system_jobs import SchedulerSystemJobService as Jobs


class TraceCleanupJobTests(SimpleTestCase):
    def test_daily_cleanup_uses_separate_success_and_failure_retention(self):
        self.assertEqual(SystemJobService.get_job('clean_api_case_execution_traces').cron, '15 2 * * *')
        with patch.object(Jobs, 'retention_days', side_effect=lambda key: {
            'API_CASE_TRACE_SUCCESS_RETENTION_DAYS': 15, 'API_CASE_TRACE_RETENTION_DAYS': 30,
        }[key]) as retention, \
                patch.object(Retention, 'cleanup', return_value={
                    'deleted_count': 500, 'batches': 1, 'has_more': False,
                    'remaining_trace_count': 0, 'remaining_step_count': 0, 'incomplete_reason': None,
                }) as cleanup:
            planned_at = timezone.now().replace(hour=2, minute=15, second=0, microsecond=0)
            result = Jobs.clean_api_case_execution_traces.__wrapped__(Jobs, planned_at=planned_at)
        self.assertEqual((result['success_retention_days'], result['failure_retention_days']), (15, 30))
        self.assertEqual(retention.call_count, 2)
        self.assertEqual(cleanup.call_args.kwargs['success_cutoff'], planned_at - timedelta(days=15))
        self.assertEqual(cleanup.call_args.kwargs['failure_cutoff'], planned_at - timedelta(days=30))
        self.assertEqual(cleanup.call_args.kwargs['success_cutoff'] - cleanup.call_args.kwargs['failure_cutoff'],
                         timedelta(days=15))

    def test_cleanup_continues_past_old_batch_limit(self):
        cutoff = timezone.now()
        with patch.object(Retention, 'delete_batch', side_effect=[1] * 205 + [0]) as delete, \
                patch.object(Retention, 'eligible') as rows:
            rows.return_value.order_by.return_value.count.return_value = 0
            result = Retention.cleanup(cutoff, cutoff)
        self.assertEqual(delete.call_count, 206)
        self.assertTrue(all(call.args == (cutoff, cutoff) for call in delete.call_args_list))
        self.assertEqual(result['deleted_count'], 205)
        self.assertFalse(result['has_more'])
        self.assertIsNone(result['incomplete_reason'])

    def test_no_progress_persists_remaining_counts_as_failed(self):
        with patch.object(Retention, 'delete_batch', return_value=0), \
                patch.object(Retention, 'eligible') as rows, \
                patch('src.apps.auto_api.services.execution_trace.retention.ApiCaseExecutionStep.objects') as steps:
            rows.return_value.order_by.return_value.count.return_value = 2
            steps.filter.return_value.count.return_value = 30
            result = Retention.cleanup(timezone.now(), timezone.now())
        self.assertTrue(result['has_more'])
        self.assertEqual((result['remaining_trace_count'], result['remaining_step_count']), (2, 30))
        self.assertIn('未取得进展', result['incomplete_reason'])
        with patch.object(ScheduleFireService, 'mark_failed') as failed, \
                patch.object(ScheduleFireService, 'mark_success') as success:
            ScheduleFireService.record_system_job_result(1, 'node', result)
        failed.assert_called_once_with(1, result['incomplete_reason'], 'node', extra_data=result)
        success.assert_not_called()

    def test_daily_cleanup_runs_off_the_maintenance_thread_and_is_not_restarted(self):
        runner = ScheduleRunner(node_name='node')
        job = SystemJobService.get_job('clean_api_case_execution_traces')
        planned_at = timezone.now().replace(hour=2, minute=15, second=0, microsecond=0)
        with patch.object(SystemJobService, 'JOBS', [job]), \
                patch.object(runner, 'is_due', side_effect=lambda cron, _: cron == job.cron), \
                patch.object(ScheduleFireService, 'create_data_cleanup_fire') as create, \
                patch('src.processes.scheduler.runner.threading.Thread') as thread:
            create.return_value = (SimpleNamespace(id=1), True)
            thread.return_value.is_alive.return_value = True
            runner.run_due_system_jobs(planned_at)
            runner.run_due_system_jobs(planned_at)
        create.assert_called_once_with(job_name=job.key, planned_at=planned_at, node_name='node')
        thread.return_value.start.assert_called_once_with()
        self.assertEqual(thread.call_args.kwargs['args'], (job.key, 1, job.handler, planned_at))

    def test_unavailable_remaining_count_is_not_reported_as_zero(self):
        with patch.object(Retention, 'delete_batch', return_value=0), patch.object(Retention, 'eligible') as rows:
            rows.return_value.order_by.return_value.count.side_effect = OperationalError(2013, 'fixture')
            result = Retention.cleanup(timezone.now(), timezone.now())
        self.assertIsNone(result['remaining_trace_count'])
        self.assertIsNone(result['remaining_step_count'])
        self.assertIsNone(result['has_more'])
        self.assertIn('剩余量统计失败', result['incomplete_reason'])
