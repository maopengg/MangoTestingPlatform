from django.db import close_old_connections, transaction
from django.db.models import Case, DateTimeField, Exists, OuterRef, Q, Value, When

from src.apps.auto_api.enums.execution_trace import ApiCaseTraceStatus
from src.apps.auto_api.models import ApiCaseExecutionTrace, ApiCaseExecutionStep
from src.apps.auto_api.models.resource_cleanup import ApiCaseExecutionResource
from src.apps.auto_api.models.callback import ApiCaseCallbackRun
from src.apps.auto_api.models.mock import ApiMockRequestLog
from src.apps.auto_api.enums.resource_cleanup import ApiResourceCleanupStatus
from src.apps.auto_api.exceptions import API_CASE_DELETE_EXECUTION_ACTIVE, AutoApiError
from src.apps.auto_api.selectors.callback import ApiCallbackSelector
from src.apps.auto_api.selectors.querysets import ApiQuerySelector
from src.common.logging import log
from src.common.logging.diagnostics import safe_exception_diagnostics


class ApiTraceRetentionService:
    CHILD_BATCH_SIZE = 500
    TRACE_BATCH_SIZE = 100

    @classmethod
    def lock_deletable_case_traces(cls, case_id):
        traces = ApiCaseExecutionTrace.objects.filter(case_id=case_id)
        ids = list(traces.select_for_update().order_by('id').values_list('id', flat=True))
        traces = traces.filter(id__in=ids)
        if traces.exclude(ApiQuerySelector.deletable_case_trace_condition()).exists():
            raise AutoApiError(API_CASE_DELETE_EXECUTION_ACTIVE)
        # 其他用例仍持有资源或回调证据时，保留其链路。
        foreign_resources = ApiCaseExecutionResource.objects.filter(trace_id=OuterRef('pk')).exclude(case_id=case_id)
        foreign_callbacks = ApiCaseCallbackRun.objects.filter(trace_id=OuterRef('pk')).exclude(case_id=case_id)
        return traces.filter(~Exists(foreign_resources), ~Exists(foreign_callbacks))

    @staticmethod
    def eligible(success_cutoff, failure_cutoff):
        # 完成的附属证据也须超过保留期；未完成或近期更新的证据不能被历史回收带走。
        owned = ApiCaseExecutionResource.objects.filter(trace_id=OuterRef('pk')).exclude(
            status=ApiResourceCleanupStatus.CLEANED.value, update_time__lt=OuterRef('retention_cutoff'))
        callbacks = ApiCaseCallbackRun.objects.filter(trace_id=OuterRef('pk')).exclude(
            ApiCallbackSelector.completed_condition(), finished_at__lt=OuterRef('retention_cutoff'))
        return ApiCaseExecutionTrace.objects.filter(
            Q(status__in=[ApiCaseTraceStatus.SUCCESS, ApiCaseTraceStatus.SKIP], create_time__lt=success_cutoff)
            | Q(status=ApiCaseTraceStatus.FAIL, create_time__lt=failure_cutoff),
            finished_at__isnull=False,
        ).annotate(retention_cutoff=Case(
            When(status=ApiCaseTraceStatus.FAIL, then=Value(failure_cutoff)),
            default=Value(success_cutoff), output_field=DateTimeField(),
        )).annotate(has_resource=Exists(owned), has_callback=Exists(callbacks)).filter(
            has_resource=False, has_callback=False).filter(
            Q(summary__review_required=False) | Q(summary__review_required__isnull=True))

    @classmethod
    def delete_batch(cls, success_cutoff, failure_cutoff):
        # 同批锁定有限父记录，共享子记录预算，避免一条短链路就消耗一个调度批次。
        with transaction.atomic():
            traces = list(cls.eligible(success_cutoff, failure_cutoff).select_for_update(
                skip_locked=True).only('id', 'status').order_by('id')[:cls.TRACE_BATCH_SIZE])
            if not traces:
                return 0
            ids = [trace.id for trace in traces]
            failed_ids = [trace.id for trace in traces if trace.status == ApiCaseTraceStatus.FAIL]
            successful_ids = [trace.id for trace in traces if trace.status != ApiCaseTraceStatus.FAIL]
            resources = list(ApiCaseExecutionResource.objects.select_for_update().filter(
                Q(trace_id__in=successful_ids, update_time__lt=success_cutoff)
                | Q(trace_id__in=failed_ids, update_time__lt=failure_cutoff),
                status=ApiResourceCleanupStatus.CLEANED.value).order_by('id').values_list(
                    'id', flat=True)[:cls.CHILD_BATCH_SIZE])
            if resources:
                return ApiCaseExecutionResource.objects.filter(pk__in=resources).delete()[0]
            callbacks = ApiCaseCallbackRun.objects.select_for_update().filter(
                Q(trace_id__in=successful_ids, finished_at__lt=success_cutoff)
                | Q(trace_id__in=failed_ids, finished_at__lt=failure_cutoff),
                ApiCallbackSelector.completed_condition())
            deliveries = list(ApiMockRequestLog.objects.filter(callback_run__in=callbacks).order_by('id').values_list(
                'id', flat=True)[:cls.CHILD_BATCH_SIZE])
            if deliveries:
                return ApiMockRequestLog.objects.filter(pk__in=deliveries).delete()[0]
            callback_ids = list(callbacks.order_by('id').values_list('id', flat=True)[:cls.CHILD_BATCH_SIZE])
            if callback_ids:
                return ApiCaseCallbackRun.objects.filter(pk__in=callback_ids).delete()[0]
            children = list(ApiCaseExecutionStep.objects.filter(trace_id__in=ids).order_by('id').values_list(
                'id', flat=True)[:cls.CHILD_BATCH_SIZE])
            if children:
                return ApiCaseExecutionStep.objects.filter(trace_id__in=ids, id__in=children).delete()[0]
            # 删除父记录前重新核验；不让批量级联带走刚变化的证据，也不绕过 Collector。
            parents = cls.eligible(success_cutoff, failure_cutoff).filter(id__in=ids).annotate(
                any_resource=Exists(ApiCaseExecutionResource.objects.filter(trace_id=OuterRef('pk'))),
                any_callback=Exists(ApiCaseCallbackRun.objects.filter(trace_id=OuterRef('pk'))),
                any_step=Exists(ApiCaseExecutionStep.objects.filter(trace_id=OuterRef('pk'))),
            ).filter(any_resource=False, any_callback=False, any_step=False)
            return parents.delete()[0]

    @classmethod
    def cleanup(cls, success_cutoff, failure_cutoff, *, stop_requested=None):
        deleted, batches = 0, 0
        reason = None
        while True:
            if stop_requested is not None and stop_requested():
                reason = '调度服务正在停止'
                break
            try:
                count = cls.delete_batch(success_cutoff, failure_cutoff)
            except Exception as error:
                code, frames = safe_exception_diagnostics(error)
                reason = f'清理批次失败：{type(error).__name__}，错误码 {code}'
                log.system.error('API 执行链路清理批次失败：%s', frames)
                break
            if not count:
                break
            deleted += count
            batches += 1

        remaining_traces = remaining_steps = None
        try:
            # 失败批次已回滚；丢弃失效连接后再尝试核算剩余量。
            if reason is not None:
                close_old_connections()
            eligible = cls.eligible(success_cutoff, failure_cutoff).order_by()
            remaining_traces = eligible.count()
            remaining_steps = (
                ApiCaseExecutionStep.objects.filter(trace_id__in=eligible.values('id')).count()
                if remaining_traces else 0
            )
        except Exception as error:
            code, frames = safe_exception_diagnostics(error)
            log.system.error('API 执行链路剩余量统计失败：%s', frames)
            diagnostic = f'剩余量统计失败：{type(error).__name__}，错误码 {code}'
            reason = f'{reason}；{diagnostic}' if reason else diagnostic
        if remaining_traces and reason is None:
            reason = '仍有符合条件的记录，但本批未取得进展（可能存在锁竞争或状态变化）'
        return {
            'deleted_count': deleted,
            'batches': batches,
            'has_more': None if remaining_traces is None else remaining_traces > 0,
            'remaining_trace_count': remaining_traces,
            'remaining_step_count': remaining_steps,
            'incomplete_reason': reason,
        }
