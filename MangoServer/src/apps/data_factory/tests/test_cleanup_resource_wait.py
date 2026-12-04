"""补清连接等待、巡检竞态与详情审计复用，不触发真实业务操作。"""
from contextlib import ExitStack
from types import SimpleNamespace as N
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from src.apps.data_factory.exceptions import (DataFactoryError, CleanupResourceWaitExceeded,
    DATA_FACTORY_CLEANUP_RESOURCE_WAIT_TIMEOUT)
from src.apps.data_factory.schemas.performance import DatasourcePerformancePolicy
from src.apps.data_factory.services.cleanup.cleanup_persistence import CleanupPersistenceService as Persistence
from src.apps.data_factory.services.governance.datasource_governor import DatasourceGovernorService as Governor
from src.apps.data_factory.services.governance.infrastructure import DatasourceInfrastructureService as Infrastructure
from src.apps.data_factory.services.recovery.execution_recovery import DataFactoryExecutionRecovery as Recovery
from src.apps.data_factory.services.cleanup.cleanup import DataFactoryCleanup as Cleanup
from src.apps.task_center.services.execution.executor_task import ExecutorTaskService as Tasks
from src.apps.task_center.selectors.querysets import TaskCenterQuerySelector


class CleanupResourceWaitTests(SimpleTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(Infrastructure.scope())
        self.lease = N(task_id=3, payload={'execution_id': 7})
        self.clock = self.stack.enter_context(patch(
            'src.apps.data_factory.services.cleanup.cleanup_persistence.monotonic', return_value=301))
        self.fenced_write = self.stack.enter_context(patch.object(
            Tasks, 'with_cleanup_lease', side_effect=lambda lease, callback: (True, callback())))

    def test_timeout_preserves_evidence_and_does_not_release_unknown_connections(self):
        with Persistence.lease(self.lease), patch.object(Governor, 'finish_connection') as release:
            with self.assertRaises(DataFactoryError) as caught:
                Persistence.check_resource_wait(0, phase='connection_slot', limit=300, group='AUTO_GROUP')
            self.assertIn('尚未发送', caught.exception.msg)
            self.assertIn('AUTO_GROUP', caught.exception.msg)
            self.assertIn('任务ID=3', caught.exception.msg.replace('：', '='))
            release.assert_not_called()
        self.assertTrue(Infrastructure.current())

    def test_wait_before_deadline_does_not_add_lease_queries_or_shorten_observation(self):
        self.clock.return_value = 299
        with Persistence.lease(self.lease):
            Persistence.check_resource_wait(0, phase='connection_slot', limit=300)
        self.fenced_write.assert_not_called()
        self.assertFalse(Infrastructure.current())

    def test_normal_case_is_not_limited_by_cleanup_wait_budget(self):
        Persistence.check_resource_wait(0, phase='connection_slot', limit=1)
        self.fenced_write.assert_not_called()

    def test_nested_steps_share_cumulative_wait_budget_and_resume_saved_budget(self):
        self.clock.return_value = 1000
        self.lease.progress = {'resource_wait_seconds': 200}
        with Persistence.lease(self.lease):
            Persistence.record_resource_wait(50)
            with Persistence.lease(self.lease):
                Persistence.record_resource_wait(51)
            with self.assertRaises(CleanupResourceWaitExceeded):
                Persistence.check_resource_wait(1000, phase='connection_slot', limit=300)
            self.assertEqual(Persistence.resource_wait_seconds(), 301)
        self.assertEqual(Persistence.resource_wait_seconds(), 0)

    def test_different_execution_does_not_inherit_other_tasks_wait(self):
        self.clock.return_value = 1000
        with Persistence.lease(self.lease):
            Persistence.record_resource_wait(301)
            other = N(task_id=4, payload={'execution_id': 8}, progress={})
            with Persistence.lease(other):
                Persistence.check_resource_wait(1000, phase='connection_slot', limit=300)
                self.assertEqual(Persistence.resource_wait_seconds(), 0)

    def test_101_item_cleanup_stops_on_first_resource_wait_failure(self):
        from src.apps.data_factory.services.cleanup.cleanup_resource import DataFactoryCleanupResourceService as Resources
        path = 'src.apps.data_factory.services.cleanup.cleanup.'
        execution = N(id=7, cleanup_status=2)
        items = [N(id=i, cleanup_status=2, cleanup_strategy=1, cleanup_resources={}) for i in range(101)]
        error = CleanupResourceWaitExceeded(DATA_FACTORY_CLEANUP_RESOURCE_WAIT_TIMEOUT, value=('AUTO exhausted',))
        with patch(path + 'DataFactoryExecution.objects') as executions, \
                patch(path + 'DataFactoryExecutionItem.objects') as query, \
                patch.object(Resources, 'validate_snapshot', side_effect=error) as validate, \
                patch.object(Cleanup, 'mark_failed') as fail, \
                patch.object(Cleanup, 'cleanup_items_in_database_transaction') as delete, \
                self.assertRaises(CleanupResourceWaitExceeded):
            executions.get.return_value = execution
            query.select_related.return_value.filter.return_value.order_by.return_value = items
            Cleanup.cleanup_execution(7, defer_resources=True)
        validate.assert_called_once_with(items[0])
        fail.assert_not_called()
        delete.assert_not_called()

    def test_replaced_worker_cannot_continue_waiting_with_old_lease(self):
        self.fenced_write.side_effect = None
        self.fenced_write.return_value = (False, None)
        with Persistence.lease(self.lease), self.assertRaises(DataFactoryError) as caught:
            Persistence.check_resource_wait(0, phase='connection_slot', limit=300)
        self.assertIn('其他执行进程接管', caught.exception.msg)

    def test_governor_full_capacity_exits_cleanup_wait_without_admitting_or_clearing(self):
        from src.apps.data_factory.enums.performance import DatasourceQueueLaneEnum
        from src.apps.data_factory.services.cleanup.cleanup_schedule import DataFactoryCleanupScheduleService
        from src.apps.data_factory.services.sql.sql_execution_audit import SqlExecutionAuditService
        policy = DatasourcePerformancePolicy()
        with Persistence.lease(self.lease), \
                patch('src.apps.data_factory.services.governance.datasource_governor.time.monotonic', return_value=0), \
                patch.object(Governor, 'target_policy', return_value=(policy, policy.elasticsearch, 'AUTO_GROUP')), \
                patch.object(Governor, 'lane', return_value=DatasourceQueueLaneEnum.CLEANUP), \
                patch.object(Governor, 'change', return_value='unconfirmed_connection') as change, \
                patch.object(Governor, 'finish_connection') as release, \
                patch.object(DataFactoryCleanupScheduleService, 'current_owner', return_value=None), \
                patch.object(SqlExecutionAuditService, 'active', return_value=None), \
                self.assertRaises(DataFactoryError):
            Governor.acquire(N(id=40), wait=True)
        self.assertEqual(change.call_count, 1)
        release.assert_not_called()

    def test_wait_failure_finishes_cleanup_task_with_evidence_not_success(self):
        from src.apps.data_factory.tests.test_cleanup_schedule import CleanupScheduleTests
        from src.apps.data_factory.services.cleanup.cleanup_schedule import DataFactoryCleanupScheduleService
        original_lease = Persistence.lease
        fixture = CleanupScheduleTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.mocks[2].side_effect = original_lease
        fixture.mocks[4].side_effect = lambda *args, **kwargs: Persistence.check_resource_wait(
            0, phase='connection_slot', limit=300, group='AUTO_GROUP')
        DataFactoryCleanupScheduleService.run_claimed_step(fixture.lease)
        fixture.mocks[5].assert_not_called()
        fixture.mocks[6].assert_called_once()
        finish = fixture.mocks[1].call_args
        self.assertIn('资源等待超过', finish.kwargs['error'])
        self.assertTrue(finish.args[1]['infrastructure_issues'])
        self.assertFalse(finish.kwargs.get('success', False))


class CleanupRecoveryOwnershipTests(SimpleTestCase):
    def test_live_task_query_requires_matching_execution_and_valid_running_lease(self):
        from django.db.models import Q
        from django.utils import timezone
        from src.apps.system.enums.executor import ExecutorTaskTypeEnum, ExecutorTaskStatusEnum
        now = timezone.now()
        with patch('src.apps.task_center.selectors.querysets.ExecutorTask.objects') as tasks, \
                patch('django.utils.timezone.now', return_value=now):
            tasks.filter.return_value.exists.return_value = False
            self.assertFalse(TaskCenterQuerySelector.has_live_cleanup(7))
        args, kwargs = tasks.filter.call_args
        self.assertEqual(args, (Q(status=ExecutorTaskStatusEnum.PENDING.value)
            | Q(status=ExecutorTaskStatusEnum.RUNNING.value, lease_expires_at__gt=now),))
        self.assertEqual(kwargs, {'task_type': ExecutorTaskTypeEnum.DATA_FACTORY_CLEANUP.value, 'business_id': 7})

    def test_live_retry_is_not_failed_by_original_execution_owner_recovery(self):
        execution = N(id=7)
        with patch.object(Persistence, 'lock_execution', return_value=execution), \
                patch.object(Cleanup, 'reconcile_verified_cleanup', return_value=False), \
                patch.object(TaskCenterQuerySelector, 'has_live_cleanup', return_value=True), \
                patch.object(Cleanup, 'mark_execution_failed') as fail:
            self.assertFalse(Recovery.fail_unverified_cleanup.__wrapped__(Recovery, execution, 'AUTO old owner'))
        fail.assert_not_called()

    def test_expired_retry_without_complete_verification_is_still_failed(self):
        execution = N(id=7)
        with patch.object(Persistence, 'lock_execution', return_value=execution), \
                patch.object(Cleanup, 'reconcile_verified_cleanup', return_value=False), \
                patch.object(TaskCenterQuerySelector, 'has_live_cleanup', return_value=False), \
                patch.object(Cleanup, 'mark_execution_failed') as fail:
            self.assertTrue(Recovery.fail_unverified_cleanup.__wrapped__(Recovery, execution, 'AUTO interrupted'))
        fail.assert_called_once_with(execution, 'AUTO interrupted')


class ExecutionDetailAuditReuseTests(SimpleTestCase):
    def test_http_detail_uses_indexed_selector_and_passes_same_audit_to_items(self):
        from src.apps.data_factory.api.views.execution import DataFactoryExecutionViews
        path = 'src.apps.data_factory.api.views.execution.'
        rows = [N(id=101)]
        execution = N(id=7, context={})
        with ExitStack() as stack:
            product = stack.enter_context(patch(path + 'ProductModuleService'))
            product.with_full_paths.return_value.select_related.return_value.get.return_value = execution
            stack.enter_context(patch(path + 'DataFactoryExecution.objects'))
            stack.enter_context(patch(path + 'DataFactoryExecutionItem.objects'))
            stack.enter_context(patch(path + 'DataFactoryExecutionSerializerC'))
            stack.enter_context(patch(path + 'DataFactoryCleanupHistoryQuerySerializer'))
            stack.enter_context(patch('src.apps.data_factory.selectors.cleanup_history.ResourceCleanupHistorySelector'))
            audit = stack.enter_context(patch(
                'src.apps.data_factory.selectors.execution_audit.ExecutionAuditSelector.factory_records', return_value=rows))
            items = stack.enter_context(patch(
                'src.apps.data_factory.api.serializers.execution_item.DataFactoryExecutionItemSerializerC'))
            stack.enter_context(patch(
                'src.apps.data_factory.api.serializers.execution_item.DataFactoryExecutionItemSerializer'))
            stack.enter_context(patch(path + 'ResponseData'))
            DataFactoryExecutionViews.detail_view.__wrapped__(
                DataFactoryExecutionViews(), N(query_params={'execution_id': '7'}))
        audit.assert_called_once_with(7)
        self.assertIs(items.call_args.kwargs['context']['factory_sql_records'], rows)

    def test_item_list_reuses_loaded_audit_and_rejects_other_execution(self):
        from rest_framework import serializers
        from src.apps.data_factory.api.serializers.execution_item import DataFactoryExecutionItemListSerializer
        rows = [N(source_id=11, source_detail={'execution_id': 7, 'execution_item_id': 11}),
                N(source_id=11, source_detail={'execution_id': 8, 'execution_item_id': 11}),
                N(source_id=None, source_detail={'execution_id': 7, 'execution_item_id': 11})]
        item = N(id=11, execution_id=7)
        serializer = DataFactoryExecutionItemListSerializer(child=serializers.Serializer(),
            context={'factory_sql_records': rows})
        with patch('src.apps.data_factory.api.serializers.execution_item.SqlExecutionRecord.objects') as records:
            serializer.to_representation([item])
        records.filter.assert_not_called()
        self.assertEqual(item._sql_execution_records, [rows[0], rows[2]])

    def test_empty_prefetched_audit_does_not_repeat_query(self):
        from rest_framework import serializers
        from src.apps.data_factory.api.serializers.execution_item import DataFactoryExecutionItemListSerializer
        serializer = DataFactoryExecutionItemListSerializer(child=serializers.Serializer(),
            context={'factory_sql_records': []})
        item = N(id=11, execution_id=7)
        with patch('src.apps.data_factory.api.serializers.execution_item.SqlExecutionRecord.objects') as records:
            serializer.to_representation([item])
        records.filter.assert_not_called()
        self.assertEqual(item._sql_execution_records, [])
