import hashlib
import json
import os
import re
import traceback as traceback_module
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db import connection
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from src.apps.monitoring.models import SystemErrorEvent
from src.common.enums.system_error import SystemErrorEventSource
from src.common.exceptions.normalization import normalize_expected_exception
from src.common.logging import log
from src.common.logging.diagnostics import safe_exception_diagnostics
from src.common.database.read_retry import is_connection_lost


class SystemErrorEventService:
    DEFAULT_RETENTION_DAYS = 30
    DEFAULT_LIMIT = 10
    MESSAGE_MAX_LENGTH = 500

    @classmethod
    def record_report_recovery_failure(cls, *, suite_id, detail_id, attempt, cause, reason, codes):
        """平台执行失败显式上报，不借通用预期异常过滤；调用方用轮次行锁去重。"""
        cls.record(service_name='api-worker', source=SystemErrorEventSource.API_WORKER,
                   request_path=f'report/{int(suite_id)}/detail/{int(detail_id)}/attempt/{int(attempt)}',
                   exception_type='ReportRecoveryFailure', message='测试执行失败，自动恢复已停止',
                   trace=json.dumps({'report_id': int(suite_id), 'detail_id': int(detail_id),
                                     'attempt': int(attempt), 'cause': cause.value, 'reason': reason,
                                     'issue_codes': [int(code) for code in codes]}, ensure_ascii=False))

    @classmethod
    def record_api_resource_cleanup_failure(cls, *, trace_id, resource_ids, code):
        service_name = settings.MANGO_SERVICE_NAME
        source = next((source for source, name in cls.SOURCE_SERVICE_MAP.items() if name == service_name),
                      SystemErrorEventSource.HTTP)
        try:
            cls.record(service_name=service_name, source=source,
                       request_path=f'execution/{int(trace_id)}/resource-cleanup',
                       exception_type='ApiResourceCleanupFailure',
                       message='API 执行资源清理未完成，请查看执行链路的资源清理记录',
                       trace=json.dumps({'execution_trace_id': int(trace_id),
                                         'resource_ids': [int(resource_id) for resource_id in resource_ids],
                                         'error_code': int(code)}))
        except Exception:
            log.system.warning('API 执行资源清理异常登记失败，执行链路ID=%s', trace_id)

    SOURCE_SERVICE_MAP = {
        SystemErrorEventSource.HTTP: 'core-api',
        SystemErrorEventSource.DRF: 'core-api',
        SystemErrorEventSource.SCHEDULER: 'scheduler-service',
        SystemErrorEventSource.API_WORKER: 'api-worker',
        SystemErrorEventSource.MCP: 'mcp-service',
        SystemErrorEventSource.REALTIME: 'realtime-service',
        SystemErrorEventSource.MONITORING: 'monitoring-service',
        SystemErrorEventSource.PERFORMANCE: 'scheduler-service',
        SystemErrorEventSource.ACTUATOR: 'actuator',
        SystemErrorEventSource.FRONTEND: 'web-console',
    }

    SOURCE_NAME_MAP = {
        SystemErrorEventSource.HTTP: '接口异常',
        SystemErrorEventSource.DRF: '接口异常',
        SystemErrorEventSource.SCHEDULER: '调度服务异常',
        SystemErrorEventSource.API_WORKER: 'API Worker异常',
        SystemErrorEventSource.MCP: 'MCP服务异常',
        SystemErrorEventSource.REALTIME: '实时服务异常',
        SystemErrorEventSource.MONITORING: '监控服务异常',
        SystemErrorEventSource.PERFORMANCE: '性能任务异常',
        SystemErrorEventSource.ACTUATOR: '执行器异常',
        SystemErrorEventSource.FRONTEND: '前端异常',
    }

    @classmethod
    def record_health_transition(cls, *, revision, service_name, source, request_path, message, trace, generation=0):
        """同一性能事件只接收更新的修订，防止旧发布者把已恢复状态覆盖回异常。"""
        exception_type = 'DatasourceExecutionHealth'
        fingerprint = cls.build_fingerprint(service_name, source, request_path, exception_type,
                                            cls.truncate(message, cls.MESSAGE_MAX_LENGTH))
        with transaction.atomic():
            previous = SystemErrorEvent.objects.select_for_update().filter(fingerprint=fingerprint).only('traceback').first()
            if previous is not None:
                try:
                    saved = json.loads(previous.traceback or '{}')
                    version, previous_generation = saved.get('revision', -1), saved.get('generation', 0)
                except (json.JSONDecodeError, AttributeError):
                    version, previous_generation = -1, 0
                if (type(version) is int and type(previous_generation) in (int, float)
                        and (previous_generation, version) >= (generation, revision)):
                    return
            cls.record(service_name=service_name, source=source, request_path=request_path,
                       exception_type=exception_type, message=message, trace=trace)

    @classmethod
    def record_exception(
            cls,
            error: Exception,
            source: str,
            request=None,
            request_path: str | None = None,
            service_name: str | None = None,
            trace: str | None = None,
    ):
        if isinstance(error, ValidationError) and source in {SystemErrorEventSource.HTTP, SystemErrorEventSource.DRF}:
            cls.record_validation(error, source, request, request_path, service_name)
            return
        if normalize_expected_exception(error):
            return
        try:
            trace_text = trace or traceback_module.format_exc()
            path = cls.resolve_request_path(request, request_path)
            cls.record_with_recovery(error,
                service_name=service_name or cls.resolve_service_name(source),
                source=source,
                request_path=path,
                exception_type=error.__class__.__name__,
                message=str(error) or error.__class__.__name__,
                trace=trace_text,
            )
        except Exception as record_error:
            cls.log_record_failure(error, record_error)

    @staticmethod
    def log_record_failure(error, record_error):
        original_code, original_frames = safe_exception_diagnostics(error)
        write_code, write_frames = safe_exception_diagnostics(record_error)
        log.system.error('event=system_error_record_failed reference=%s original_type=%s '
                         'original_driver_number=%s original_diagnostics=%s recording_type=%s '
                         'recording_driver_number=%s recording_diagnostics=%s',
                         uuid.uuid4().hex, type(error).__name__, original_code, original_frames,
                         type(record_error).__name__, write_code, write_frames)

    @classmethod
    def record_with_recovery(cls, error, **payload):
        try:
            cls.record(**payload)
        except Exception as record_error:
            # 先保存原始定位证据；数据库持续不可用时仍能从服务 error.log 找到首因。
            cls.log_record_failure(error, record_error)
            if connection.in_atomic_block or not is_connection_lost(record_error):
                return
            try:
                connection.close()
                # 写入可能已提交但回执丢失。按既有指纹补齐，不再次增加出现次数。
                now = timezone.now()
                payload['message'] = cls.truncate(payload['message'], cls.MESSAGE_MAX_LENGTH)
                fingerprint = cls.build_fingerprint(payload['service_name'], payload['source'],
                    payload['request_path'], payload['exception_type'], payload['message'])
                defaults = {key: value for key, value in payload.items() if key != 'trace'}
                defaults.update(traceback=payload.get('trace'), last_seen_at=now)
                item, created = SystemErrorEvent.objects.get_or_create(fingerprint=fingerprint, defaults=defaults)
                if not created:
                    SystemErrorEvent.objects.filter(pk=item.pk).update(**defaults, update_time=now)
            except Exception as retry_error:
                cls.log_record_failure(error, retry_error)

    @classmethod
    def record_validation(cls, error, source, request=None, request_path=None, service_name=None):
        # 只保留受限字段路径和标准错误码，错误文案可能回显密码、代码或用户输入。
        labels = {'null': '不接受null', 'required': '缺少必填字段', 'blank': '不接受空字符串',
                  'invalid': '格式或规则不匹配', 'max_length': '超过最大长度', 'min_length': '小于最小长度',
                  'max_value': '超过最大值', 'min_value': '小于最小值', 'invalid_choice': '无效选项',
                  'not_a_list': '应为列表', 'empty': '不接受空列表', 'does_not_exist': '关联对象不存在',
                  'incorrect_type': '字段类型错误'}
        items = set()
        visited = 0

        def collect(value, path='', depth=0):
            nonlocal visited
            visited += 1
            if visited > 200 or depth > 6:
                return
            if isinstance(value, dict):
                for key, child in value.items():
                    field = str(key)
                    if not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]{0,63}', field):
                        field = 'field'
                    collect(child, f'{path}.{field}' if path else field, depth + 1)
                    if visited >= 200:
                        break
            elif isinstance(value, (list, tuple)):
                for child in value[:50]:
                    collect(child, path, depth + 1)
            else:
                code = getattr(value, 'code', 'invalid')
                if code in {'unique', 'unique_together'}:
                    return
                items.add((path or 'non_field_errors', code if code in labels else 'invalid'))

        collect(error.detail)
        if not items:
            return
        summary = '；'.join(f'{field}: {code}（{labels[code]}）' for field, code in sorted(items))
        try:
            cls.record_with_recovery(error,
                service_name=service_name or cls.resolve_service_name(source), source=source,
                request_path=cls.resolve_request_path(request, request_path),
                exception_type='RequestValidationError', message=f'接口校验失败，待排查：{summary}',
                trace='参数校验诊断（仅包含字段路径及错误码，不保存请求值）\n' + summary,
            )
        except Exception:
            log.system.warning('参数校验诊断记录失败')

    @classmethod
    def record(
            cls,
            service_name: str,
            source: str,
            request_path: str | None,
            exception_type: str,
            message: str,
            trace: str | None = None,
    ):
        now = timezone.now()
        normalized_message = cls.truncate(message, cls.MESSAGE_MAX_LENGTH)
        fingerprint = cls.build_fingerprint(service_name, source, request_path, exception_type, normalized_message)
        defaults = {
            'service_name': service_name,
            'source': source,
            'request_path': request_path,
            'exception_type': exception_type,
            'message': normalized_message,
            'traceback': trace,
            'last_seen_at': now,
        }
        updated = SystemErrorEvent.objects.filter(fingerprint=fingerprint).update(
            count=F('count') + 1,
            traceback=trace,
            message=normalized_message,
            last_seen_at=now,
            update_time=now,
        )
        if updated:
            return
        try:
            SystemErrorEvent.objects.create(fingerprint=fingerprint, **defaults)
        except IntegrityError:
            SystemErrorEvent.objects.filter(fingerprint=fingerprint).update(
                count=F('count') + 1,
                traceback=trace,
                message=normalized_message,
                last_seen_at=now,
                update_time=now,
            )

    @classmethod
    def list_recent(cls, limit: int = DEFAULT_LIMIT) -> list[dict]:
        queryset = SystemErrorEvent.objects.order_by('-last_seen_at', '-id')[:limit]
        return [cls.serialize(item) for item in queryset]

    @staticmethod
    def queryset(keyword: str = '', sources: list[str] | None = None):
        queryset = SystemErrorEvent.objects.all()
        if sources:
            queryset = queryset.filter(source__in=sources)
        if keyword:
            queryset = queryset.filter(
                Q(request_path__icontains=keyword)
                | Q(service_name__icontains=keyword)
                | Q(exception_type__icontains=keyword)
                | Q(message__icontains=keyword)
            )
        return queryset

    @classmethod
    def count(cls) -> int:
        return SystemErrorEvent.objects.count()

    @classmethod
    async def alist_recent(cls, limit: int = DEFAULT_LIMIT) -> list[dict]:
        queryset = SystemErrorEvent.objects.order_by('-last_seen_at', '-id')[:limit]
        return [cls.serialize(item) async for item in queryset]

    @classmethod
    async def acount(cls) -> int:
        return await SystemErrorEvent.objects.acount()

    @classmethod
    def cleanup_expired(cls, days: int | None = None) -> int:
        retention_days = days or cls.DEFAULT_RETENTION_DAYS
        cutoff_time = timezone.now() - timedelta(days=retention_days)
        return SystemErrorEvent.objects.filter(last_seen_at__lt=cutoff_time).delete()[0]

    @classmethod
    def serialize(cls, item: SystemErrorEvent) -> dict:
        validation = item.exception_type == 'RequestValidationError'
        recovered = False
        if item.exception_type == 'DatasourceExecutionHealth':
            try:
                health = json.loads(item.traceback or '{}')
            except (TypeError, ValueError):
                health = None
            if isinstance(health, dict):
                recovered = (health.get('active') is False
                             and type(health.get('resolved_at')) in (int, float)
                             and health['resolved_at'] > 0)
        return {
            'time': cls.format_time(item.last_seen_at),
            'sort_time': cls.ensure_aware(item.last_seen_at),
            'source': 'system_error_event',
            'event_source': item.source,
            'source_name': '接口校验失败' if validation else cls.SOURCE_NAME_MAP.get(item.source, item.source),
            'object_id': item.id,
            'title': item.request_path or item.service_name,
            'message': item.message,
            'service_name': item.service_name,
            'exception_type': item.exception_type,
            'traceback': item.traceback,
            'status': 'success' if recovered else 'warning' if validation else 'error',
            'status_name': '已恢复' if recovered else '待排查' if validation else '异常',
            'count': item.count,
            'link': None,
            'log_query': f'service="{item.service_name}" AND fingerprint="{item.fingerprint}"',
        }

    @classmethod
    def resolve_service_name(cls, source: str) -> str:
        return os.getenv('SERVICE_NAME') or os.getenv('APP_SERVICE_NAME') or cls.SOURCE_SERVICE_MAP.get(source,
                                                                                                        'core-api')

    @staticmethod
    def resolve_request_path(request, request_path: str | None):
        if request_path:
            return request_path[:255]
        if not request:
            return None
        method = getattr(request, 'method', None)
        path = getattr(request, 'path', None) or getattr(request, 'path_info', None)
        if method and path:
            return f'{method} {path}'[:255]
        return str(path)[:255] if path else None

    @staticmethod
    def build_fingerprint(
            service_name: str,
            source: str,
            request_path: str | None,
            exception_type: str,
            message: str,
    ) -> str:
        raw = '|'.join([service_name or '', source or '', request_path or '', exception_type or '', message or ''])
        return hashlib.sha256(raw.encode('utf-8')).hexdigest()

    @staticmethod
    def truncate(value: str | None, length: int) -> str:
        text = value or ''
        return text[:length]

    @staticmethod
    def format_time(value):
        value = SystemErrorEventService.ensure_aware(value)
        return timezone.localtime(value).strftime('%Y-%m-%d %H:%M:%S') if value else None

    @staticmethod
    def ensure_aware(value):
        if value and timezone.is_naive(value):
            value = timezone.make_aware(value, timezone.get_current_timezone())
        return value


def record_system_error(error: Exception, source: str, **kwargs):
    """供 Django ``import_string`` 加载的稳定模块级入口。"""
    return SystemErrorEventService.record_exception(error, source, **kwargs)
