import base64
from collections import defaultdict
from datetime import timezone as datetime_timezone
from django.utils import timezone
from django.db.models import F, Q, Count

from src.apps.auto_api.models import ApiCaseCallbackRun, ApiMockRequestLog
from src.apps.auto_api.selectors.case_configuration import ApiCaseConfigurationSelector
from src.apps.auto_api.exceptions import AutoApiError, API_CALLBACK_EXECUTION_FAILED
from src.apps.user.services.authorization.permission import PermissionMenuService, ProjectProductScopeService, GUEST_ROLE_NAME
from src.common.exceptions import RESOURCE_ACCESS_DENIED


class ApiCallbackSelector:
    @staticmethod
    def completed_condition():
        from src.apps.auto_api.enums.callback import CallbackRunStatus
        return Q(status__in=[CallbackRunStatus.PASSED.value, CallbackRunStatus.FAILED.value,
            CallbackRunStatus.TIMEOUT.value, CallbackRunStatus.CANCELLED.value],
            finished_at__isnull=False, active_key__isnull=True)

    @classmethod
    def case_deletion_summary(cls, case_id):
        completed = cls.completed_condition()
        return ApiCaseCallbackRun.objects.filter(case_id=case_id).aggregate(
            completed=Count('id', filter=completed), unfinished=Count('id', filter=~completed))

    @staticmethod
    def timestamp(value):
        if value is None:
            return None
        if timezone.is_naive(value):
            value = timezone.make_aware(value, timezone.get_default_timezone())
        return value.astimezone(datetime_timezone.utc).isoformat()

    @staticmethod
    def require_access(user, case_id):
        if user is None:
            raise AutoApiError(RESOURCE_ACCESS_DENIED)
        permissions = PermissionMenuService.permission_keys_for_user(user)
        if not getattr(user, 'is_super_admin', False) and (
            not getattr(user, 'role_id', None) or getattr(getattr(user, 'role', None), 'name', None) == GUEST_ROLE_NAME
        ):
            raise AutoApiError(RESOURCE_ACCESS_DENIED)
        if not {'api.case:read', 'api.mock:read'} <= permissions:
            raise AutoApiError(RESOURCE_ACCESS_DENIED)
        if not ApiCaseConfigurationSelector.scoped_cases([case_id], user).exists():
            raise AutoApiError(RESOURCE_ACCESS_DENIED)

    @classmethod
    def results(cls, *, user, case_id, trace_id=None, run_id=None, trigger_step_key=None, page=1, page_size=10):
        cls.require_access(user, case_id)
        queryset = ApiCaseCallbackRun.objects.filter(case_id=case_id).select_related('mock_config')
        if not (PermissionMenuService.is_effective_super_admin(user)
                or ProjectProductScopeService.can_view_all_project_data(user)):
            queryset = queryset.filter(mock_config__project_product_id__in=
                                       ProjectProductScopeService.project_product_ids_for_user(user))
        if trace_id:
            queryset = queryset.filter(trace__trace_id=trace_id)
        if run_id:
            queryset = queryset.filter(pk=run_id)
        if trigger_step_key:
            queryset = queryset.filter(rule__trigger_step_key=trigger_step_key)
        count = queryset.count()
        start = (page - 1) * page_size
        runs = list(queryset.only(
            'id', 'rule', 'status', 'mock_config__name', 'error_message',
            'started_at', 'deadline', 'finished_at',
        ).order_by('-id')[start:start + page_size])
        event_ids, delivery_counts, first_received = defaultdict(set), defaultdict(int), {}
        if runs:
            # 仅扫描本页投递的必要字段，禁用日志默认排序，并保留事件 ID 的大小写语义。
            rows = ApiMockRequestLog.objects.filter(callback_run_id__in=[run.id for run in runs]).order_by(
            ).values_list('callback_run_id', 'callback_evidence__event_id', 'create_time')
            for callback_run_id, event_id, received_at in rows.iterator():
                event_ids[callback_run_id].add(event_id)
                delivery_counts[callback_run_id] += 1
                first_received[callback_run_id] = min(first_received.get(callback_run_id, received_at), received_at)
        items = []
        for run in runs:
            received_at = first_received.get(run.id)
            items.append({'id': run.id, 'name': run.rule['name'], 'status': run.status,
                          'check_definitions': [
                              {key: check.get(key, '') for key in ('key', 'type', 'source', 'field')}
                              for check in run.rule.get('checks', [])
                          ],
                          'mock_name': run.mock_config.name, 'error_message': run.error_message,
                          'events': len(event_ids[run.id]),
                          'deliveries': delivery_counts[run.id],
                          'started_at': cls.timestamp(run.started_at), 'deadline': cls.timestamp(run.deadline),
                          'finished_at': cls.timestamp(run.finished_at),
                          'wait_ms': max(0, round((received_at - run.started_at).total_seconds() * 1000))
                          if received_at else None})
        return {'items': items, 'count': count, 'page': page, 'page_size': page_size}

    @classmethod
    def deliveries(cls, *, user, case_id, run_id, page=1, page_size=10, delivery_id=None):
        cls.require_access(user, case_id)
        run = ApiCaseCallbackRun.objects.select_related('mock_config').filter(pk=run_id, case_id=case_id).first()
        if run is None:
            raise AutoApiError(RESOURCE_ACCESS_DENIED)
        if not ProjectProductScopeService.has_project_product(user, run.mock_config.project_product_id):
            raise AutoApiError(RESOURCE_ACCESS_DENIED)
        queryset = run.deliveries.order_by('create_time', 'id')
        if delivery_id:
            queryset = queryset.filter(pk=delivery_id)
        else:
            queryset = queryset.annotate(**{
                f'evidence_{key}': F(f'callback_evidence__{key}') for key in (
                    'event_id', 'body_length', 'body_sha256', 'evidence_complete', 'evidence_expired',
                )
            }).defer('callback_evidence', 'request_data', 'response_data')
        start = (page - 1) * page_size
        items = []
        for delivery in queryset[start:start + page_size]:
            evidence = delivery.callback_evidence if delivery_id else {
                key: getattr(delivery, f'evidence_{key}') for key in (
                    'event_id', 'body_length', 'body_sha256', 'evidence_complete', 'evidence_expired',
                )
            }
            data = {'id': delivery.id, 'trace_id': delivery.trace_id, 'event_id': evidence['event_id'],
                    'received_at': cls.timestamp(delivery.create_time), 'passed': delivery.assertion_passed,
                    'response_status': delivery.response_status, 'checks': delivery.assertion_results,
                    'body_length': evidence['body_length'], 'body_sha256': evidence['body_sha256'],
                    'evidence_complete': evidence['evidence_complete']}
            data['evidence_expired'] = evidence['evidence_expired']
            if delivery_id:
                data.update(headers=evidence['request_headers'],
                            raw_body=base64.b64decode(evidence['raw_body_base64']).decode('utf-8', errors='replace'),
                            business_body=evidence['business_body'])
            items.append(data)
        return {'items': items, 'count': queryset.count(), 'page': page, 'page_size': page_size}

    @classmethod
    def download(cls, *, user, case_id, run_id, delivery_id):
        cls.require_access(user, case_id)
        if 'api.mock:read' not in PermissionMenuService.permission_keys_for_user(user):
            raise AutoApiError(RESOURCE_ACCESS_DENIED)
        delivery = ApiMockRequestLog.objects.select_related('callback_run__mock_config').filter(
            pk=delivery_id, callback_run_id=run_id, callback_run__case_id=case_id,
        ).first()
        if delivery is None or not ProjectProductScopeService.has_project_product(
            user, delivery.callback_run.mock_config.project_product_id,
        ):
            raise AutoApiError(RESOURCE_ACCESS_DENIED)
        evidence = delivery.callback_evidence
        if evidence['evidence_expired'] or not evidence['evidence_complete']:
            raise AutoApiError(API_CALLBACK_EXECUTION_FAILED, value=('原始证据不完整或已经到期，不能下载',))
        return base64.b64decode(evidence['raw_body_base64'])
