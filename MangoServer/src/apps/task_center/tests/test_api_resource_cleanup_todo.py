from datetime import timedelta
from types import SimpleNamespace as N
from unittest.mock import Mock, patch

from django.test import SimpleTestCase
from django.utils import timezone

from src.apps.auto_api.enums.resource_cleanup import ApiResourceCleanupStatus as State
from src.apps.auto_api.selectors.resource_cleanup import ApiResourceCleanupSelector as Selector
from src.apps.task_center.enums import WorkbenchTodoEventTypeEnum as Event, WorkbenchTodoStatusEnum as Status
from src.apps.task_center.services.workbench.api_resource_cleanup import ApiResourceCleanupTodoService as Service
from src.apps.task_center.services.workbench.todo import WorkbenchTodoService as Todos


class ApiResourceCleanupTodoTests(SimpleTestCase):
    def setUp(self):
        self.record = N(id=8, case_id=7, test_env=0, rule={}, status=State.FAILED.value, error_message='归属证据不足',
            case=N(project_product=Mock(), module_id=3, case_people_id=4),
            trace=N(trace_id='AUTO_TRACE', user_id=5, finished_at=timezone.now()))
        self.todo = N(id=1, status=Status.PENDING.value, details={}, save=Mock(),
                      create_time=timezone.now() - timedelta(minutes=6), occurred_at=timezone.now() - timedelta(minutes=6))
        self.query = Mock()
        self.query.select_for_update.return_value.filter.return_value.first.return_value = self.todo
        self.query.filter.return_value.values_list.return_value = [8]
        self.enter(patch('src.apps.task_center.services.workbench.api_resource_cleanup.WorkbenchTodo.objects', self.query))
        self.read = self.enter(patch.object(Selector, 'cleanup_attention_record', return_value=self.record))
        self.upsert = self.enter(patch.object(Todos, '_upsert', return_value=self.todo))
        self.resolve = self.enter(patch.object(Todos, '_resolve_queryset'))
        self.notify = self.enter(patch.object(Todos, '_notify_owner', return_value=True))

    def enter(self, context):
        value = context.start()
        self.addCleanup(context.stop)
        return value

    def sync(self):
        Service.sync.__wrapped__(Service, 8)

    def test_failure_notifies_once_without_changing_business_result(self):
        self.sync()
        self.sync()
        self.notify.assert_called_once()
        key, values = self.upsert.call_args.args
        self.assertEqual(key, 'api-resource-cleanup:8')
        self.assertEqual(values['event_type'], Event.API_RESOURCE_CLEANUP_FAILED.value)
        self.assertEqual(values['source_id'], 7)
        self.assertEqual(values['details']['resource_id'], 8)
        self.assertEqual(values['details']['fallback_owner_id'], 4)
        self.assertFalse(self.upsert.call_args.kwargs['notify_owner'])
        self.assertNotIn('error_message', values['details'])

    def test_transient_failure_within_grace_does_not_send_email(self):
        self.todo.occurred_at = timezone.now()
        self.sync()
        self.upsert.assert_called_once()
        self.notify.assert_not_called()

    def test_complete_observation_resolves_without_resending_failure(self):
        self.record.status = State.CLEANED.value
        self.sync()
        self.resolve.assert_called_once()
        self.notify.assert_not_called()

    def test_in_progress_missing_and_unfinished_original_request_are_not_falsely_settled(self):
        for state in (State.CLEANING.value, State.PREPARED.value):
            self.record.status = state
            self.sync()
        self.read.return_value = None
        self.sync()
        self.resolve.assert_not_called()
        self.notify.assert_not_called()

    def test_worker_restart_reconciliation_includes_old_unfinished_and_pending_todos(self):
        with patch.object(Selector, 'cleanup_attention_ids', return_value=[9]), patch.object(Service, 'sync') as sync:
            result = Service.reconcile()
        self.assertEqual([call.args[0] for call in sync.call_args_list], [8, 9])
        self.assertEqual(result['api_resource_cleanup_scanned'], 2)

    def test_finalized_request_without_cleanup_result_gets_its_own_todo(self):
        self.record.status = State.OWNED.value
        self.sync()
        self.upsert.assert_called_once()

    def test_case_owner_receives_notice_before_product_fallback(self):
        with patch('src.apps.user.selectors.authorization.AuthorizationScopeSelector.queryset') as users:
            users.return_value.filter.return_value = [N(id=4)]
            owners = Todos._owners(N(event_type=Event.API_RESOURCE_CLEANUP_FAILED.value,
                                    details={'fallback_owner_id': 4}, project_product=Mock()))
        self.assertEqual(owners[0].id, 4)

    def test_new_failure_after_verified_recovery_resets_notification_episode(self):
        self.todo.status = Status.HANDLED.value
        self.todo.details = {'owner_notified': True}
        self.sync()
        values = self.upsert.call_args.args[1]
        self.assertFalse(values['details']['owner_notified'])
        self.assertGreater(values['occurred_at'], self.todo.occurred_at)
