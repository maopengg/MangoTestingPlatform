"""故障注入只使用隔离控制存储，不写共享业务数据源。"""
import copy
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.db import OperationalError
from django.test import SimpleTestCase

from src.apps.data_factory.enums.performance import DatasourcePermitKindEnum, DatasourceQueueLaneEnum
from src.apps.data_factory.exceptions import DataFactoryError
from src.apps.data_factory.schemas.performance import DatasourcePerformancePolicy, DatasourceTypeBudget
from src.apps.data_factory.services.governance.datasource_governor import DatasourceGovernorService as Governor
from src.apps.data_factory.services.recovery.permit_reconciliation import DatasourcePermitReconciliationService as Recovery
from src.apps.data_factory.services.sql.sql_execution_audit import SqlExecutionAuditHandle, SqlExecutionAuditService as Audit
from src.apps.data_factory.tests.test_datasource_performance import AtomicMemoryStore


class PermitRetentionAndSchedulerTests(SimpleTestCase):
    def test_scheduled_monitor_persists_pagination_and_requests_only_confirmed_recovery(self):
        store = SimpleNamespace(control_connection=lambda: nullcontext(),
            get=Mock(return_value={'after_id': 100}), set=Mock())
        with patch.object(Governor, 'store', return_value=store), \
                patch.object(Recovery, 'monitor', return_value={
                    'groups': [{'suspect_count': 2, 'connection_waiting': True}], 'errors': [],
                    'recovered_count': 1, 'next_cursor': 200}) as monitor:
            result = Recovery.scheduled_monitor()
        monitor.assert_called_once_with(after_id=100, recover=True)
        store.set.assert_called_once_with('monitor:cursor', {'after_id': 200}, ttl=None)
        self.assertEqual(result['datasource_suspect_permits'], 2)
        self.assertEqual(result['datasource_reconciled_permits'], 1)

    def test_retention_preserves_running_unresolved_and_referenced_audit_records(self):
        with patch.object(Recovery, 'referenced_audit_ids', return_value={77}), \
                patch('src.apps.data_factory.services.sql.sql_execution_audit.SqlExecutionRecord.objects') as records:
            eligible = records.filter.return_value.exclude.return_value.filter.return_value.exclude.return_value
            eligible.order_by.return_value.values_list.return_value.__getitem__.side_effect = [[1, 2], [3], []]
            eligible.filter.return_value.delete.side_effect = [(2, {}), (1, {})]
            self.assertEqual(Audit.cleanup_expired('cutoff'), 3)
        records.filter.assert_called_once_with(create_time__lt='cutoff')
        records.filter.return_value.exclude.assert_called_once_with(status='running')
        from django.db.models import Q
        records.filter.return_value.exclude.return_value.filter.assert_called_once_with(
            Q(source_detail__outcome_unknown__isnull=True)
            | ~Q(source_detail__outcome_unknown=True)
            | Q(source_detail__outcome_resolution__basis='owned_resource_verified'))
        records.filter.return_value.exclude.return_value.filter.return_value.exclude.assert_called_once_with(id__in={77})
        self.assertEqual(eligible.filter.return_value.delete.call_count, 2)
        self.assertEqual([entry.kwargs for entry in eligible.filter.call_args_list],
                         [{'id__gte': 1, 'id__lte': 2}, {'id__gte': 3, 'id__lte': 3}])

    def test_retention_json_null_semantics_keep_only_unresolved_evidence(self):
        import sqlite3
        from django.db.backends.sqlite3.base import DatabaseWrapper
        from src.apps.data_factory.models import SqlExecutionRecord
        with patch.object(Recovery, 'referenced_audit_ids', return_value={77}), \
                patch('src.apps.data_factory.services.sql.sql_execution_audit.SqlExecutionRecord.objects') as records:
            records.filter.return_value.exclude.return_value.filter.return_value.exclude.return_value.delete.return_value = (0, {})
            Audit.cleanup_expired('cutoff')
            condition = records.filter.return_value.exclude.return_value.filter.call_args.args[0]
        query = SqlExecutionRecord.objects.filter(condition).exclude(status='running').exclude(
            id__in={77}).order_by().values_list('id', flat=True).query
        connection = DatabaseWrapper({'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'})
        sql, params = query.get_compiler(connection=connection).as_sql()
        with sqlite3.connect(':memory:') as database:
            database.execute('CREATE TABLE sql_execution_record (id INTEGER, status TEXT, source_detail TEXT)')
            database.executemany('INSERT INTO sql_execution_record VALUES (?, ?, ?)', [
                (1, 'success', '{}'), (2, 'fail', '{}'),
                (3, 'fail', '{"outcome_unknown":false}'),
                (4, 'timeout', '{"outcome_unknown":true}'),
                (5, 'timeout', '{"outcome_unknown":true,"outcome_resolution":{"basis":"owned_resource_verified"}}'),
                (6, 'running', '{}'), (77, 'success', '{}'),
                (7, 'timeout', '{"outcome_unknown":true,"outcome_resolution":null}'),
                (8, 'timeout', '{"outcome_unknown":true,"outcome_resolution":{}}'),
                (9, 'timeout', '{"outcome_unknown":true,"outcome_resolution":{"basis":"unverified"}}'),
            ])
            self.assertEqual({row[0] for row in database.execute(sql.replace('%s', '?'), params)}, {1, 2, 3, 5})

    def test_retention_does_not_delete_when_permit_evidence_cannot_be_read(self):
        with patch.object(Recovery, 'referenced_audit_ids', side_effect=OperationalError(2013, 'offline')), \
                patch('src.apps.data_factory.services.sql.sql_execution_audit.SqlExecutionRecord.objects') as records:
            with self.assertRaises(OperationalError):
                Audit.cleanup_expired('cutoff')
        records.filter.assert_not_called()

    def test_monitor_failure_does_not_prevent_cleanup_and_todo_reconciliation(self):
        from src.processes.scheduler.system_jobs import SchedulerSystemJobService
        with patch.object(Audit, 'recover_stale', return_value={}), \
                patch('src.apps.data_factory.services.recovery.execution_recovery.DataFactoryExecutionRecovery.recover',
                      return_value={'cleanup_checked': 1}) as cleanup, \
                patch('src.apps.task_center.services.workbench.todo.WorkbenchTodoService.reconcile_non_auth_todos',
                      return_value={'todos_checked': 1}) as todos, \
                patch.object(Recovery, 'scheduled_monitor', side_effect=OperationalError(2013, 'offline')):
            result = SchedulerSystemJobService.reconcile_workbench_todos.__wrapped__(SchedulerSystemJobService)
        cleanup.assert_called_once()
        todos.assert_called_once()
        self.assertTrue(result['datasource_monitor_failed'])
        self.assertEqual(result['cleanup_checked'], 1)
