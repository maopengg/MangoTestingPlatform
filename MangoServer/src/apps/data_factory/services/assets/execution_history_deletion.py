from collections import defaultdict

from django.db.models import Q

from src.apps.data_factory.enums import (
    DataFactoryCleanupStatusEnum,
    DataFactoryCleanupStrategyEnum,
    DataFactoryExecutionStatusEnum,
)
from src.apps.data_factory.exceptions import (
    DATA_SOURCE_BINDING_CLEANUP_REQUIRED,
    DATA_SOURCE_BINDING_EXECUTION_ACTIVE,
    DataFactoryError,
)
from src.apps.data_factory.models import DataFactoryExecution, DataFactoryExecutionItem
from src.apps.system.enums.executor import ExecutorTaskStatusEnum
from src.apps.task_center.selectors.querysets import TaskCenterQuerySelector


def history_delete_blocker(linked, executions):
    active_statuses = (DataFactoryExecutionStatusEnum.PENDING.value, DataFactoryExecutionStatusEnum.PROCEED.value)
    cleanup_tasks = TaskCenterQuerySelector.factory_cleanup_tasks().using(linked.db).filter(
        business_id__in=executions.order_by().values('pk'),
    )
    if executions.filter(status__in=active_statuses).exists() or cleanup_tasks.exclude(
        status__in=ExecutorTaskStatusEnum.terminal_values(),
    ).exists():
        return DataFactoryError(DATA_SOURCE_BINDING_EXECUTION_ACTIVE)

    disposable = Q(cleanup_status=DataFactoryCleanupStatusEnum.SUCCESS.value) | Q(
        cleanup_status=DataFactoryCleanupStatusEnum.SKIPPED.value,
        cleanup_strategy=DataFactoryCleanupStrategyEnum.NONE.value,
    )
    pending_execution_no = linked.exclude(disposable).order_by('pk').values_list(
        'execution__execution_no', flat=True,
    ).first()
    if pending_execution_no is not None:
        return DataFactoryError(DATA_SOURCE_BINDING_CLEANUP_REQUIRED, value=(pending_execution_no,))
    return None


def remove_execution_history(*, using, execution_scope=None, **detail_scope):
    """调用方锁定所属资产，并在同一事务中完成校验、删除历史与删除资产。"""
    details = DataFactoryExecutionItem.objects.using(using)
    batches = DataFactoryExecution.objects.using(using)
    linked = details.filter(**detail_scope)
    if execution_scope is not None:
        scoped_batches = batches.filter(**execution_scope)
        linked = linked.filter(execution_id__in=scoped_batches.order_by().values('pk'))
    else:
        scoped_batches = batches.filter(pk__in=linked.order_by().values('execution_id'))
    executions = list(scoped_batches.select_for_update().order_by('pk'))
    execution_ids = [execution.pk for execution in executions]
    if not execution_ids:
        return
    blocker = history_delete_blocker(linked, batches.filter(pk__in=execution_ids))
    if blocker:
        raise blocker

    removed_aliases = defaultdict(set)
    for execution_id, alias in linked.values_list('execution_id', 'alias'):
        removed_aliases[execution_id].add(alias)
    linked.delete()

    remaining_aliases = defaultdict(set)
    for execution_id, alias in details.filter(execution_id__in=execution_ids).values_list('execution_id', 'alias'):
        remaining_aliases[execution_id].add(alias)
    batches.filter(pk__in=set(execution_ids).difference(remaining_aliases)).delete()

    changed = []
    for execution in executions:
        if execution.pk not in remaining_aliases:
            continue
        removed = removed_aliases[execution.pk] - remaining_aliases[execution.pk]
        context = execution.context
        if not isinstance(context, dict) or not removed.intersection(context):
            continue
        execution.context = {key: value for key, value in context.items() if key not in removed}
        changed.append(execution)
    batches.bulk_update(changed, ['context'])
