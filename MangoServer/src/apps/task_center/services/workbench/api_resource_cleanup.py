from django.db import transaction
from django.utils import timezone

from src.apps.auto_api.enums.resource_cleanup import ApiResourceCleanupStatus as State
from src.apps.auto_api.selectors.resource_cleanup import ApiResourceCleanupSelector
from src.apps.task_center.enums import (
    WorkbenchTodoEventTypeEnum as Event, WorkbenchTodoSourceTypeEnum as Source,
    WorkbenchTodoSeverityEnum as Severity, WorkbenchTodoStatusEnum as Status,
)
from src.apps.task_center.models import WorkbenchTodo
from src.apps.task_center.schemas.workbench import ApiResourceCleanupTodoDetails


class ApiResourceCleanupTodoService:
    @classmethod
    @transaction.atomic
    def sync(cls, resource_id):
        from src.apps.task_center.services.workbench.todo import WorkbenchTodoService as Todos
        record = ApiResourceCleanupSelector.cleanup_attention_record(resource_id, lock=True)
        key = f'api-resource-cleanup:{resource_id}'
        existing = WorkbenchTodo.objects.select_for_update().filter(event_key=key).first()
        # 台账缺失不等于零残留；只接受正式清理器保存的已验证终态。
        if record is None:
            return
        if record.status == State.CLEANED.value:
            Todos._resolve_queryset(WorkbenchTodo.objects.filter(event_key=key), '原资源清理及完整回查已确认完成')
            return
        if record.status in (State.PREPARED.value, State.CLEANING.value):
            return
        if record.status != State.FAILED.value and record.trace.finished_at is None:
            return
        previous = dict(existing.details or {}) if existing else {}
        same_episode = existing is not None and existing.status == Status.PENDING.value
        details = ApiResourceCleanupTodoDetails(
            resource_id=record.id, case_id=record.case_id, trace_id=record.trace.trace_id,
            test_env=record.test_env, resource_type=record.rule.get('resource_type', 'sql_es'),
            failure_reason=(record.error_message or '')[:500],
            owner_notified=previous.get('owner_notified', False) if same_episode else False,
            fallback_owner_id=record.case.case_people_id or record.trace.user_id,
        )
        todo = Todos._upsert(key, {
            'source_type': Source.API_CASE.value, 'event_type': Event.API_RESOURCE_CLEANUP_FAILED.value,
            'source_id': record.case_id, 'project_product': record.case.project_product,
            'module_id': record.case.module_id, 'severity': Severity.DANGER.value,
            'title': f'API资源清理未完成：Case {record.case_id}',
            'summary': (f'资源台账 {record.id} 尚未确认清理完成；Case业务结果独立判定。'
                        f'原因：{details.failure_reason or "原执行已结束，尚未形成完整清理验证结果"}。'
                        '请查看原执行证据，仅恢复原资源清理，不要重跑Case。'),
            'occurred_at': existing.occurred_at if same_episode else timezone.now(),
            'details': details.model_dump(mode='json'),
        }, notify_owner=False)
        if (todo.status == Status.PENDING.value and not details.owner_notified
                and timezone.now() >= todo.occurred_at + Todos.CLEANUP_NOTIFICATION_GRACE):
            if Todos._notify_owner(todo):
                todo.details = {**todo.details, 'owner_notified': True}
                todo.save(update_fields=['details', 'update_time'])

    @classmethod
    def reconcile(cls):
        ids = set(ApiResourceCleanupSelector.cleanup_attention_ids())
        ids.update(WorkbenchTodo.objects.filter(
            event_type=Event.API_RESOURCE_CLEANUP_FAILED.value, status=Status.PENDING.value
        ).values_list('details__resource_id', flat=True))
        for resource_id in sorted(value for value in ids if isinstance(value, int)):
            cls.sync(resource_id)
        return {'api_resource_cleanup_scanned': len(ids)}
