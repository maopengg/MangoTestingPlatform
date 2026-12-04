from contextlib import contextmanager
from contextvars import ContextVar
from time import monotonic
from threading import RLock

from src.apps.data_factory.services.governance.infrastructure import DatasourceInfrastructureService

_cleanup_lease = ContextVar('data_factory_cleanup_lease', default=None)
_resource_wait_budget = ContextVar('data_factory_cleanup_resource_wait_budget', default=None)


class CleanupPersistenceService:
    @staticmethod
    def lock_execution(execution_id):
        from src.apps.data_factory.models import DataFactoryExecution
        return DataFactoryExecution.objects.select_for_update().get(id=execution_id)

    @staticmethod
    @contextmanager
    def lease(lease, *, wait_budget=None):
        previous = _cleanup_lease.get()
        budget = wait_budget or (_resource_wait_budget.get() if previous is lease else None)
        if budget is None:
            budget = {'seconds': float(getattr(lease, 'progress', {}).get('resource_wait_seconds', 0)),
                      'lock': RLock()}
        budget_token = _resource_wait_budget.set(budget)
        token = _cleanup_lease.set(lease)
        try:
            yield
        finally:
            _cleanup_lease.reset(token)
            _resource_wait_budget.reset(budget_token)

    @staticmethod
    def resource_wait_budget():
        return _resource_wait_budget.get()

    @staticmethod
    def record_resource_wait(seconds):
        budget = _resource_wait_budget.get()
        if budget is not None:
            with budget['lock']:
                budget['seconds'] += max(0, seconds)

    @staticmethod
    def resource_wait_seconds():
        budget = _resource_wait_budget.get()
        if budget is None:
            return 0.0
        with budget['lock']:
            return budget['seconds']

    @staticmethod
    def write(callback):
        lease = _cleanup_lease.get()
        if lease is None:
            return callback()
        from src.apps.task_center.services.execution.executor_task import ExecutorTaskService
        accepted, result = ExecutorTaskService.with_cleanup_lease(lease, callback)
        if not accepted:
            raise DatasourceInfrastructureService.cleanup_error('清理任务已由其他执行进程接管，当前进程已停止处理。请查看该任务的最新清理状态', task_id=getattr(lease, 'task_id', None))
        return result

    @classmethod
    def check(cls):
        cls.write(lambda: True)

    @classmethod
    def check_resource_wait(cls, started, *, phase, limit=None, database_id=None, group=None):
        lease = _cleanup_lease.get()
        if lease is None:
            return
        if limit is None:
            from src.apps.data_factory.services.governance.datasource_governor import DatasourceGovernorService
            limit = DatasourceGovernorService.policy().cleanup_completion_seconds
        waited = max(0, monotonic() - started, cls.resource_wait_seconds())
        if waited < limit:
            return
        cls.check()
        # 等待预算与实际处理、连续观察预算分开；退出等待不表示历史连接已关闭。
        from src.apps.data_factory.exceptions import CleanupResourceWaitExceeded, DATA_FACTORY_CLEANUP_RESOURCE_WAIT_TIMEOUT
        reason = (
            f'清理资源等待超过 {limit} 秒，当前等待中的数据源操作尚未发送。'
            f'等待阶段：{phase}，任务累计资源等待 {waited:.2f} 秒，实例组：{group or "未解析"}。'
            '本次清理未完成，已保留原资源快照和历史连接占用；需核实连接关闭后再恢复，禁止直接清空占用'
        )
        error = CleanupResourceWaitExceeded(DATA_FACTORY_CLEANUP_RESOURCE_WAIT_TIMEOUT, value=(reason,))
        DatasourceInfrastructureService.annotate(error,
            task_id=lease.task_id, execution_id=lease.payload.get('execution_id'),
            database_id=database_id)
        DatasourceInfrastructureService.capture(error)
        raise error

    @classmethod
    def save(cls, instance, fields=None):
        from src.apps.data_factory.models import DataFactoryExecutionItem
        if isinstance(instance, DataFactoryExecutionItem) and (fields is None or 'cleanup_resources' in fields):
            from src.apps.data_factory.services.cleanup.cleanup_history import ResourceCleanupHistoryService
            return cls.write(lambda: ResourceCleanupHistoryService.save_factory_state(instance, fields))
        cls.write(lambda: instance.save(update_fields=fields) if fields else instance.save())
