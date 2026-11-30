import socket
import threading
from datetime import datetime, timedelta

from apscheduler.triggers.cron import CronTrigger
from django.utils import timezone
from mangotools.enums import StatusEnum

from src.apps.system.enums import RuntimeServiceName
from src.apps.system.services.runtime_center.heartbeat import ServiceHeartbeatService
from src.apps.system.services.runtime_center.system_error_event import SystemErrorEventSource
from src.apps.task_center.enums import ScheduleFireSourceTypeEnum
from src.apps.task_center.selectors.querysets import TaskCenterQuerySelector
from src.apps.task_center.services.scheduling.consumer import ScheduleFireConsumer
from src.apps.task_center.services.scheduling.fire import ScheduleFireService
from src.apps.task_center.services.scheduling.task_group_execution import (
    ScheduledTaskGroupExecutionService,
)
from src.common.decorators.retry import async_task_db_connection
from src.common.decorators.system_error import system_error_guard
from src.common.logging import log
from src.common.logging.diagnostics import safe_exception_diagnostics
from src.processes.scheduler.system_jobs import SchedulerSystemJobService


class ScheduleRunner:
    def __init__(
            self,
            node_name: str | None = None,
            poll_interval: int = 30,
            lookback_minutes: int = 1,
            dispatch_batch_size: int = 50,
            cleanup_only: bool = False,
    ):
        self.node_name = node_name or socket.gethostname()
        self.poll_interval = poll_interval
        self.lookback_minutes = lookback_minutes
        self.dispatch_batch_size = dispatch_batch_size
        self.cleanup_only = cleanup_only
        self.running = True
        self.stop_event = threading.Event()
        self.dispatch_wakeup_event = threading.Event()
        self.dispatch_consumer = ScheduleFireConsumer(
            self.node_name,
            self.stop_event,
            self.dispatch_wakeup_event,
        )
        self.dispatch_consumer_thread = None
        self.cleanup_threads = []
        self.cleanup_activity = []
        self.cleanup_retire_events = []
        self.cleanup_thread_limit = 0
        self.datasource_recovery_thread = None
        self.maintenance_thread = None
        self.trace_cleanup_thread = None

    @system_error_guard(
        source=SystemErrorEventSource.SCHEDULER,
        request_path='run_scheduler',
        service_name=RuntimeServiceName.SCHEDULER,
    )
    def run_forever(self):
        from src.apps.data_factory.services.governance.datasource_governor import DatasourceGovernorService
        DatasourceGovernorService.policy()
        mode = '仅消费数据工厂清理任务' if self.cleanup_only else '定时触发、任务分发及数据工厂清理'
        log.system.info(f'scheduler-service 启动：node={self.node_name}，模式={mode}')
        if not self.cleanup_only:
            self.start_dispatch_consumer()
        self.start_cleanup_consumers()
        self.start_datasource_recovery()
        self.start_maintenance_consumer()
        try:
            while self.running and not self.stop_event.is_set():
                if not self.cleanup_only:
                    self.ensure_dispatch_consumer()
                self.start_cleanup_consumers()
                self.start_datasource_recovery()
                self.start_maintenance_consumer()
                ServiceHeartbeatService.beat_if_due(
                    self,
                    RuntimeServiceName.SCHEDULER,
                    instance_name=self.node_name,
                    metadata={
                        'dispatch_batch_size': self.dispatch_batch_size,
                        'poll_interval': self.poll_interval,
                        'lookback_minutes': self.lookback_minutes,
                        'dispatch_consumer_alive': self.is_dispatch_consumer_alive(),
                        'cleanup_consumers_alive': self.is_cleanup_consumers_alive(),
                        'cleanup_consumer_threads': self.cleanup_thread_limit,
                        'cleanup_live_threads': sum(thread.is_alive() for thread in self.cleanup_threads),
                        'cleanup_only': self.cleanup_only,
                        'datasource_maintenance_healthy': self.datasource_maintenance_healthy(),
                        'datasource_recovery_alive': bool(self.datasource_recovery_thread
                                                         and self.datasource_recovery_thread.is_alive()),
                        'maintenance_consumer_alive': bool(self.maintenance_thread
                                                           and self.maintenance_thread.is_alive()),
                    },
                )
                if not self.cleanup_only:
                    self.tick()
                self.stop_event.wait(min(self.poll_interval, 10) if self.cleanup_only else self.poll_interval)
        finally:
            self.stop()

    def start_dispatch_consumer(self):
        if self.is_dispatch_consumer_alive() or self.stop_event.is_set():
            return
        self.dispatch_consumer_thread = threading.Thread(
            target=self.dispatch_consumer.run_forever,
            name=f'mango-schedule-fire-consumer-{self.node_name}',
            daemon=True,
        )
        self.dispatch_consumer_thread.start()

    def start_maintenance_consumer(self):
        if self.stop_event.is_set() or (self.maintenance_thread and self.maintenance_thread.is_alive()):
            return
        # 只保留一个串行维护消费者，不积压内存队列，也不因下一次扫描重复启动长任务。
        self.maintenance_thread = threading.Thread(
            target=self.consume_maintenance, name=f'scheduler-maintenance-{self.node_name}', daemon=True,
        )
        self.maintenance_thread.start()

    def consume_maintenance(self):
        from django.db import close_old_connections, connections
        try:
            while not self.stop_event.is_set():
                close_old_connections()
                try:
                    self.recover_inline_cleanup()
                    if not self.cleanup_only and not self.stop_event.is_set():
                        now = timezone.now().replace(second=0, microsecond=0)
                        for offset in range(self.lookback_minutes):
                            if self.stop_event.is_set():
                                break
                            self.run_due_system_jobs(now - timedelta(minutes=offset))
                except Exception as error:
                    code, frames = safe_exception_diagnostics(error)
                    log.system.error('调度维护循环失败：node=%s type=%s database_code=%s traceback=%s',
                                     self.node_name, type(error).__name__, code, frames)
                finally:
                    close_old_connections()
                self.stop_event.wait(min(self.poll_interval, 10) if self.cleanup_only else self.poll_interval)
        finally:
            connections.close_all()

    def start_datasource_recovery(self):
        from src.apps.data_factory.services.recovery.mysql_session_recovery import MysqlSessionRecoveryService
        if self.stop_event.is_set() or (self.datasource_recovery_thread and self.datasource_recovery_thread.is_alive()):
            return
        self.datasource_recovery_thread = threading.Thread(target=MysqlSessionRecoveryService.consume,
            args=(self.stop_event,), name=f'datasource-recovery-{self.node_name}', daemon=True)
        self.datasource_recovery_thread.start()

    @staticmethod
    def recover_inline_cleanup():
        from src.apps.data_factory.services.recovery.execution_recovery import DataFactoryExecutionRecovery
        try:
            # 仅核查失联同步执行并记录失败责任，不执行删除，也不触发定时业务任务。
            DataFactoryExecutionRecovery.recover_inline_cleanup()
        except Exception as error:
            code, frames = safe_exception_diagnostics(error)
            log.system.error('同步清理失联责任核查失败，执行控制记录仍保留：type=%s database_code=%s traceback=%s',
                             type(error).__name__, code, frames)

    def start_cleanup_consumers(self):
        from django.db import close_old_connections
        from src.apps.data_factory.services.cleanup.cleanup_schedule import DataFactoryCleanupScheduleService
        from src.apps.data_factory.services.governance.datasource_governor import DatasourceGovernorService

        def consume(index, retire):
            from time import monotonic
            while not self.stop_event.is_set() and not retire.is_set():
                try:
                    close_old_connections()
                    # 多消费者时保留一个观察通道，长 SQL 批次不能占满所有采样执行位。
                    # 单消费者仍走原混合路径，不让 SQL 清理失去领取者。
                    worked = DataFactoryCleanupScheduleService.run_next(
                        observations_only=self.cleanup_thread_limit > 1 and index == 0)
                    self.cleanup_activity[index] = monotonic()
                    self.stop_event.wait(0.1 if worked else 1)
                except Exception:
                    log.system.exception('数据工厂持久清理调度失败')
                    self.stop_event.wait(2)
                finally:
                    close_old_connections()

        if self.stop_event.is_set():
            return
        desired = DatasourceGovernorService.policy().cleanup_consumer_threads
        self.cleanup_thread_limit = desired
        # 只让多余线程在当前阶段完成后退出，不撤销租约、不打断删除或观察证据写入。
        for retire in self.cleanup_retire_events[desired:]:
            retire.set()
        for index in range(desired):
            if index < len(self.cleanup_threads) and self.cleanup_threads[index].is_alive():
                continue
            retire = threading.Event()
            thread = threading.Thread(target=consume, args=(index, retire), name=f'mango-cleanup-{index}', daemon=True)
            if index < len(self.cleanup_threads):
                self.cleanup_activity[index] = 0.0
                self.cleanup_retire_events[index] = retire
                self.cleanup_threads[index] = thread
            else:
                self.cleanup_activity.append(0.0)
                self.cleanup_retire_events.append(retire)
                self.cleanup_threads.append(thread)
            thread.start()

    @staticmethod
    def datasource_maintenance_healthy():
        from src.apps.data_factory.services.pool.pool_maintenance import DatasourcePoolMaintenance
        return DatasourcePoolMaintenance.healthy()

    def is_cleanup_consumers_alive(self):
        from time import monotonic
        now = monotonic()
        required = self.cleanup_thread_limit
        return (required > 0 and len(self.cleanup_threads) >= required
                and len(self.cleanup_retire_events) >= required and len(self.cleanup_activity) >= required
                and all(thread.is_alive() for thread in self.cleanup_threads[:required])
                and all(not retire.is_set() for retire in self.cleanup_retire_events[:required])
                and all(value > 0 and now - value < 90 for value in self.cleanup_activity[:required]))

    def ensure_dispatch_consumer(self):
        if not self.is_dispatch_consumer_alive():
            log.system.warning(
                f'scheduler-service 触发记录消费者未运行，正在重新启动：node={self.node_name}'
            )
            self.start_dispatch_consumer()

    def is_dispatch_consumer_alive(self) -> bool:
        return bool(self.dispatch_consumer_thread and self.dispatch_consumer_thread.is_alive())

    def request_stop(self):
        self.running = False
        self.stop_event.set()
        self.dispatch_wakeup_event.set()

    def stop(self):
        self.request_stop()
        maintenance = getattr(self, 'maintenance_thread', None)
        if maintenance is not None and maintenance.is_alive() and maintenance is not threading.current_thread():
            maintenance.join()
        trace_cleanup = self.trace_cleanup_thread
        if trace_cleanup and trace_cleanup.is_alive() and trace_cleanup is not threading.current_thread():
            trace_cleanup.join()
        recovery = getattr(self, 'datasource_recovery_thread', None)
        if recovery is not None and recovery.is_alive() and recovery is not threading.current_thread():
            recovery.join()
        for thread in self.cleanup_threads:
            if thread.is_alive() and thread is not threading.current_thread():
                # 当前物理删除、观察或快照写入完成后才退出，不能两秒后静默丢弃 daemon。
                thread.join()
        if (
                self.dispatch_consumer_thread
                and self.dispatch_consumer_thread.is_alive()
                and self.dispatch_consumer_thread is not threading.current_thread()
        ):
            self.dispatch_consumer_thread.join()
        from src.apps.data_factory.services.pool.datasource_pool import DatasourcePoolRegistry
        from src.apps.data_factory.services.pool.protocol_pool import ProtocolPoolRegistry
        DatasourcePoolRegistry.close_all()
        ProtocolPoolRegistry.close_all()

    @async_task_db_connection(max_retries=1, retry_delay=1)
    def tick(self):
        now = timezone.now().replace(second=0, microsecond=0)
        for offset in range(self.lookback_minutes):
            planned_at = now - timedelta(minutes=offset)
            self.create_due_time_task_fires(planned_at)
        self.dispatch_wakeup_event.set()

    def create_due_time_task_fires(self, planned_at: datetime):
        time_tasks = TaskCenterQuerySelector.time_tasks().filter(cron__isnull=False)
        for time_task in time_tasks:
            if not time_task.cron or not self.is_due(time_task.cron, planned_at):
                continue
            if self.has_api_auth_to_refresh(time_task.id) or self.has_ui_auth_to_refresh(time_task.id):
                token_fire, token_created = ScheduleFireService.create_token_refresh_fire(
                    time_task=time_task,
                    planned_at=planned_at,
                    node_name=self.node_name,
                )
                if token_created:
                    try:
                        api_refresh_count = self.refresh_api_auth(time_task.id)
                        ui_refresh_count = self.refresh_ui_auth(time_task.id)
                        ScheduleFireService.mark_success(
                            token_fire.id,
                            self.node_name,
                            extra_data={
                                'refresh_count': api_refresh_count + ui_refresh_count,
                                'api_refresh_count': api_refresh_count,
                                'ui_refresh_count': ui_refresh_count,
                            },
                        )
                    except Exception as error:
                        ScheduleFireService.mark_failed(token_fire.id, str(error), self.node_name)
            tasks = list(TaskCenterQuerySelector.tasks().filter(
                status=StatusEnum.SUCCESS.value,
                timing_strategies=time_task.id,
            ).select_related('task_group').distinct())
            grouped_tasks = {}
            standalone_tasks = []
            for task in tasks:
                if task.task_group_id:
                    grouped_tasks.setdefault(task.task_group_id, []).append(task)
                else:
                    standalone_tasks.append(task)

            for task in standalone_tasks:
                for test_env in task.test_envs or []:
                    ScheduleFireService.create_test_suite_fire(
                        task,
                        time_task,
                        test_env,
                        planned_at,
                        self.node_name,
                    )

            for group_tasks in grouped_tasks.values():
                group = group_tasks[0].task_group
                for test_env in group.test_envs or []:
                    execution, _fires = ScheduledTaskGroupExecutionService.prepare(
                        group,
                        time_task,
                        group_tasks,
                        test_env,
                        planned_at,
                        node_name=self.node_name,
                    )
                    # prepare 可能命中已存在的触发记录；无论是否新建，都检查一次
                    # 批次完成状态，避免生成失败的任务组长期等待。
                    ScheduledTaskGroupExecutionService.try_finalize(execution.id)

    def run_due_system_jobs(self, planned_at: datetime):
        # 页面展示与调度执行必须共用同一份任务定义，避免新增任务只展示但从未触发。
        from src.apps.task_center.services.scheduling.system_job import SystemJobService

        jobs = [
            (
                job.key,
                job.cron,
                ScheduleFireService.create_data_cleanup_fire
                if job.source_type == ScheduleFireSourceTypeEnum.DATA_CLEANUP.value
                else ScheduleFireService.create_system_job_fire,
                job.handler,
            )
            for job in SystemJobService.JOBS
        ]
        # 性能任务恢复尚未纳入管理页面，保留原有后台任务行为。
        jobs.append((
            'recover_perf_runs',
            '* * * * *',
            ScheduleFireService.create_system_job_fire,
            SchedulerSystemJobService.recover_perf_runs,
        ))
        for job_name, cron, fire_creator, handler in jobs:
            if self.stop_event.is_set():
                break
            if not self.is_due(cron, planned_at):
                continue
            is_trace_cleanup = job_name == 'clean_api_case_execution_traces'
            if is_trace_cleanup and self.trace_cleanup_thread and self.trace_cleanup_thread.is_alive():
                continue
            fire, created = fire_creator(job_name=job_name, planned_at=planned_at, node_name=self.node_name)
            if not created:
                continue
            if is_trace_cleanup:
                # 夜间积压清理可能跨越多个调度周期，不占用串行维护消费者。
                self.trace_cleanup_thread = threading.Thread(
                    target=self._run_trace_cleanup, args=(job_name, fire.id, handler, planned_at),
                    name=f'scheduler-trace-cleanup-{self.node_name}', daemon=True,
                )
                try:
                    self.trace_cleanup_thread.start()
                except RuntimeError:
                    ScheduleFireService.mark_failed(fire.id, '无法启动执行链路清理线程', self.node_name)
                continue
            handler_kwargs = {'schedule_fire_id': fire.id} if job_name == 'scan_data_factory_entity_field_updates' else {}
            self._execute_system_job(job_name, fire.id, handler, **handler_kwargs)

    def _run_trace_cleanup(self, job_name, fire_id, handler, planned_at):
        from django.db import connections

        try:
            self._execute_system_job(job_name, fire_id, handler, planned_at=planned_at,
                                     stop_requested=self.stop_event.is_set)
        finally:
            connections.close_all()

    def _execute_system_job(self, job_name, fire_id, handler, **handler_kwargs):
        try:
            result = handler(**handler_kwargs)
            ScheduleFireService.record_system_job_result(
                fire_id, self.node_name, result if isinstance(result, dict) else None,
            )
        except Exception as error:
            code, frames = safe_exception_diagnostics(error)
            log.system.error('系统维护任务失败：job=%s fire=%s type=%s database_code=%s traceback=%s',
                             job_name, fire_id, type(error).__name__, code, frames)
            ScheduleFireService.mark_failed(
                fire_id, f'系统维护任务失败：{job_name}，异常类型 {type(error).__name__}，错误码 {code}', self.node_name,
            )

    @staticmethod
    def refresh_api_auth(timing_strategy_id: int):
        try:
            from src.apps.auto_api.services.execution.base.api_base_test_setup.auth_manager import ApiAuthManager
            return ApiAuthManager.refresh_by_time_task(timing_strategy_id)
        except Exception as error:
            log.system.error(
                f'scheduler-service 执行 API 授权 Token 定时刷新异常：time_task={timing_strategy_id}, error={error}')
            raise

    @staticmethod
    def has_api_auth_to_refresh(timing_strategy_id: int) -> bool:
        from src.apps.auto_api.services.execution.base.api_base_test_setup.auth_manager import ApiAuthManager
        return ApiAuthManager.has_timing_refresh_config(timing_strategy_id)

    @staticmethod
    def refresh_ui_auth(timing_strategy_id: int):
        try:
            from src.apps.auto_ui.services.authentication.ui_auth import UiAuthManager
            return UiAuthManager.refresh_by_time_task(timing_strategy_id)
        except Exception as error:
            log.system.error(
                f'scheduler-service 执行 UI 授权定时刷新异常：time_task={timing_strategy_id}, error={error}')
            raise

    @staticmethod
    def has_ui_auth_to_refresh(timing_strategy_id: int) -> bool:
        from src.apps.auto_ui.services.authentication.ui_auth import UiAuthManager
        return UiAuthManager.has_timing_refresh_config(timing_strategy_id)

    @staticmethod
    def is_due(cron: str, planned_at: datetime) -> bool:
        try:
            trigger = CronTrigger.from_crontab(cron)
            previous = planned_at - timedelta(seconds=1)
            next_fire = trigger.get_next_fire_time(None, previous)
            if next_fire is None:
                return False
            return next_fire.replace(tzinfo=None, second=0, microsecond=0) == planned_at.replace(tzinfo=None)
        except Exception as error:
            log.system.error(f'解析定时策略 cron 失败：cron={cron}, error={error}')
            return False
