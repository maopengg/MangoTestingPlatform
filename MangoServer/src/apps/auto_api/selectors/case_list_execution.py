"""列表按展示版本、环境读取执行元数据；不读取完整结果或对象存储。"""
import hashlib
from copy import copy
from itertools import islice
from types import SimpleNamespace

from django.db.models import BigIntegerField, BooleanField, Case, CharField, DateTimeField, Exists, F, IntegerField, OuterRef, Q, Subquery, Value, When
from django.db.models import Window
from django.db.models.functions import Cast, Coalesce, RowNumber
from django.db.models.fields.json import KeyTextTransform
from mangotools.enums import TaskEnum

from src.apps.auto_api.enums.execution_trace import ApiCaseTraceSourceType
from src.apps.auto_api.enums.case import ApiCaseListResultStateEnum as ResultState, ApiCaseReleaseStatusEnum
from src.apps.auto_api.models import (
    ApiCase, ApiCaseExecutionTrace, ApiCaseRelease,
)
from src.apps.auto_api.selectors.querysets import ApiQuerySelector
from src.apps.test_center.selectors.querysets import TestCenterQuerySelector
from src.apps.test_center.selectors.execution_result import ExecutionResultAccessSelector
from src.apps.test_center.enums.environment import EnvironmentEnum
from src.apps.test_center.enums.reporting import ReportExecutionPhaseEnum
from src.apps.test_center.enums import TestCaseTypeEnum


class ApiCaseListExecutionSelector:
    @staticmethod
    def result_record(case_id, result):
        """只读取已选 Trace 的正文记录；缺失时不得借用其他版本或执行。"""
        if not result or not result.get('trace_id'):
            return None
        return ExecutionResultAccessSelector.api_trace_results().filter(
            target_id=case_id, trace_id=result['trace_id'], test_env=result['test_env'],
        ).order_by('-id').first()

    @classmethod
    def collect(cls, case_ids, test_env=None, *, version=None, release_id=None):
        """分页后批量合并结果；限制每批大小，避免版本子查询在历史查询中反复展开。"""
        ids = iter(dict.fromkeys(case_ids))
        results = {}
        while batch := list(islice(ids, 200)):
            results.update(cls.collect_batch(batch, test_env, version=version, release_id=release_id))
        return results

    @classmethod
    def completed_statuses_for_releases(cls, releases):
        states = {case_id: SimpleNamespace(list_version_id=release.id) for case_id, release in releases.items()}
        if not states:
            return {}
        return dict(cls.matching_traces(states, None).values_list('case_id', 'display_status'))

    @classmethod
    def collect_batch(cls, case_ids, test_env, *, version=None, release_id=None, by_environment=False):
        versions = cls.with_versions(ApiCase.objects.filter(pk__in=case_ids))
        if version is not None:
            versions = versions.annotate(list_version=Value(version, output_field=CharField()),
                list_version_id=Value(release_id, output_field=BigIntegerField()))
        states = {row['id']: SimpleNamespace(**row, list_fingerprint='', list_status=None,
            list_trace_id=None, list_phase=None, list_started_at=None, list_result_env=None,
            list_result_release=None, list_has_history=False, list_active=False)
            for row in versions.values('id', 'list_version', 'list_version_id')}
        if not states:
            return {}
        editing = [key for key, row in states.items() if row.list_version == 'unpublished']
        for key, fingerprint in cls.editing_fingerprints(editing).items():
            states[key].list_fingerprint = fingerprint
        results = {} if by_environment else states

        def result_row(case_id, environment):
            key = (case_id, environment) if by_environment else case_id
            if key not in results:
                results[key] = copy(states[case_id])
            return results[key]

        traces = cls.matching_traces(states, test_env, by_environment=by_environment)
        trace_ids = list(traces.values_list('id', flat=True))
        # 正文不参与查询；先按有效终态选出 Trace，再批量回读展示元数据。
        latest = cls.with_trace_status(ApiCaseExecutionTrace.objects.filter(pk__in=trace_ids), include_queued=True)
        latest = latest.annotate(result_release=KeyTextTransform('case_release_id', 'summary'))
        for trace in latest.values('case_id', 'trace_id', 'display_status', 'report_phase', 'started_at',
                                   'test_env', 'result_release'):
            row = result_row(trace['case_id'], trace['test_env'])
            row.list_status, row.list_trace_id = trace['display_status'], trace['trace_id']
            row.list_phase, row.list_started_at = trace['report_phase'], trace['started_at']
            row.list_result_env = trace['test_env']
            row.list_result_release = trace['result_release']
        active = cls.matching_traces(states, test_env, by_environment=by_environment, completed_only=False).filter(
            display_status__in=[TaskEnum.STAY_BEGIN.value, TaskEnum.PROCEED.value])
        for trace in active.values('case_id', 'test_env', 'display_status'):
            if trace['display_status'] in (TaskEnum.STAY_BEGIN.value, TaskEnum.PROCEED.value):
                states[trace['case_id']].list_active = True
                result_row(trace['case_id'], trace['test_env']).list_active = True
        unmatched_editing = [] if by_environment else [key for key in editing if states[key].list_status is None]
        history = cls.valid_traces(unmatched_editing, test_env)
        for key in history.order_by().values_list('case_id', flat=True).distinct():
            states[key].list_has_history = True
        queue_condition = Q(pk__in=[])
        for key, row in states.items():
            if row.list_version_id is not None:
                queue_condition |= Q(case_id=key, api_case_release_id=row.list_version_id)
            elif row.list_version == 'unpublished':
                queue_condition |= Q(case_id=key, api_case_release__status=ApiCaseReleaseStatusEnum.FROZEN.value)
        queued = TestCenterQuerySelector.test_suite_details().filter(queue_condition,
            type=TestCaseTypeEnum.API.value, status=TaskEnum.STAY_BEGIN.value,
        ).exclude(test_suite__status=TaskEnum.STOPPED.value)
        if test_env is not None:
            queued = queued.filter(test_env=test_env)
        partition = [F('case_id'), F('test_env')] if by_environment else [F('case_id')]
        queued = queued.annotate(result_rank=Window(RowNumber(), partition_by=partition,
            order_by=[F('update_time').desc(), F('id').desc()])).filter(result_rank=1)
        for detail in queued.values('case_id', 'update_time', 'test_env'):
            states[detail['case_id']].list_active = True
            result_row(detail['case_id'], detail['test_env']).list_active = True
        return {key: cls.presentation(row, test_env) for key, row in results.items()}

    @staticmethod
    def valid_traces(case_ids, test_env):
        traces = ApiCaseExecutionTrace.objects.filter(case_id__in=case_ids).exclude(
            source_type=ApiCaseTraceSourceType.DEBUG_CASE).filter(
            Q(summary__partial_execution__isnull=True) | ~Q(summary__partial_execution__in=(True, 'True', 'true')))
        return traces if test_env is None else traces.filter(test_env=test_env)

    @classmethod
    def matching_traces(cls, states, test_env, *, by_environment=False, completed_only=True):
        traces = cls.valid_traces(states, test_env).exclude(summary__has_key='legacy_api_version').annotate(
            matched_version=Cast(KeyTextTransform('case_release_id', 'summary'), CharField()))
        condition = Q(pk__in=[])
        for key, row in states.items():
            if row.list_version_id is not None:
                condition |= Q(case_id=key, matched_version=str(row.list_version_id))
            elif row.list_version == 'unpublished':
                condition |= Q(case_id=key) & cls.editing_trace_condition()
        partition = [F('case_id'), F('test_env')] if by_environment else [F('case_id')]
        traces = cls.with_trace_status(traces.filter(condition), include_queued=True)
        if completed_only:
            traces = cls.completed_traces(traces)
        return traces.order_by().annotate(result_rank=Window(RowNumber(),
            partition_by=partition, order_by=[F('started_at').desc(), F('id').desc()])).filter(result_rank=1)

    @staticmethod
    def completed_traces(traces):
        # 先过滤终态再取最近一条，否则新执行会遮住同版本已有结论。
        return traces.filter(display_status__in=[TaskEnum.FAIL.value, TaskEnum.SUCCESS.value,
            TaskEnum.WARNING.value, TaskEnum.STOPPED.value]).filter(
                Q(report_phase__isnull=True) | ~Q(report_phase=ReportExecutionPhaseEnum.AUTOMATIC_RECOVERY.value))

    @staticmethod
    def editing_trace_condition():
        frozen = ApiCaseRelease.objects.filter(
            api_case_id=OuterRef('case_id'), status=ApiCaseReleaseStatusEnum.FROZEN.value,
        ).annotate(version_key=Cast('id', CharField())).filter(version_key=OuterRef('matched_version'))
        legacy = Q(summary__case_release_id__isnull=True) | Q(summary__case_release_id=None)
        return ~Q(summary__has_key='legacy_api_version') & (Q(Exists(frozen)) | (legacy & (
            Q(summary__execution_source='editing') | (Q(summary__execution_source__isnull=True)
                & Q(summary__case_revision_id__isnull=True)))))

    @classmethod
    def filter_queryset_by_results(cls, queryset, values):
        """先匹配全部候选 ID，再计数分页，不能仅过滤当前页。"""
        ids = queryset.values_list('pk', flat=True).iterator(chunk_size=200)
        matched = []
        statuses = {int(value) for value in values if str(value).isdigit()}
        while batch := list(islice(ids, 200)):
            for key, row in cls.collect(batch).items():
                if (row['state'] in values or row['status'] in statuses
                    or (row['status'] is None and TaskEnum.STAY_BEGIN.value in statuses)):
                    matched.append(key)
        return queryset.filter(pk__in=matched)

    @staticmethod
    def editing_fingerprints(case_ids):
        # 列表提交只校验草稿和主 Case 的并发令牌，不读取请求头正文。
        drafts = ApiCaseRelease.objects.filter(
            api_case_id__in=case_ids, status=ApiCaseReleaseStatusEnum.DRAFT.value,
        ).values_list('api_case_id', 'id', 'api_case__update_time')
        return {case_id: hashlib.sha256(f'{draft_id}:{updated_at.isoformat()}'.encode()).hexdigest()
                for case_id, draft_id, updated_at in drafts}

    @staticmethod
    def with_versions(queryset):
        candidates = ApiCaseRelease.objects.filter(api_case_id=OuterRef('pk'), status='prepublished').order_by('-id')
        published = ApiQuerySelector.current_published_case_releases().filter(
            api_case_id=OuterRef('pk')).order_by('-version_no')
        return queryset.annotate(
            list_candidate_id=Subquery(candidates.values('id')[:1]),
            list_published_id=Subquery(published.values('id')[:1]),
        ).annotate(
            list_version_id=Coalesce('list_candidate_id', 'list_published_id'),
            list_version=Case(When(list_candidate_id__isnull=False, then=Value('prepublished')),
                              When(list_published_id__isnull=False, then=Value('published')),
                              default=Value('unpublished'), output_field=CharField()),
        )

    @classmethod
    def annotate(cls, queryset, test_env, *, fingerprint_case_ids=None, version=None, release_id=None):
        queryset = cls.with_versions(queryset)
        if version is not None:
            queryset = queryset.annotate(list_version=Value(version, output_field=CharField()),
                                         list_version_id=Value(release_id, output_field=BigIntegerField()))
        editing = queryset.filter(list_version='unpublished')
        if fingerprint_case_ids is not None:
            editing = editing.filter(pk__in=fingerprint_case_ids)
        ids = list(editing.values_list('id', flat=True))
        fingerprints = cls.editing_fingerprints(ids)
        queryset = queryset.annotate(list_fingerprint=Case(
            *(When(pk=case_id, then=Value(value)) for case_id, value in fingerprints.items()),
            default=Value(''), output_field=CharField()))
        traces = ApiCaseExecutionTrace.objects.filter(case_id=OuterRef('pk')).exclude(
            source_type=ApiCaseTraceSourceType.DEBUG_CASE).filter(
                Q(summary__partial_execution__isnull=True) | ~Q(summary__partial_execution__in=(True, 'True', 'true'))).annotate(
                    matched_version=Cast(KeyTextTransform('case_release_id', 'summary'), CharField()))
        if test_env is not None:
            traces = traces.filter(test_env=test_env)
        exact = traces.exclude(summary__has_key='legacy_api_version').filter(
            Q(matched_version=Cast(OuterRef('list_version_id'), CharField()))
            | (Q(case_id__in=ids) & cls.editing_trace_condition()))
        active = cls.with_trace_status(exact, include_queued=True)
        exact = cls.completed_traces(active).order_by('-started_at', '-id')
        queryset = queryset.annotate(
            list_trace_id=Subquery(exact.values('trace_id')[:1]),
            list_status=Subquery(exact.values('display_status')[:1]),
            list_phase=Subquery(exact.values('report_phase')[:1]),
            list_started_at=Subquery(exact.values('started_at')[:1]),
            list_result_env=Subquery(exact.values('test_env')[:1]),
            list_result_release=Subquery(exact.values('matched_version')[:1]),
            list_has_history=Exists(traces),
            list_active=Exists(active.filter(display_status__in=[TaskEnum.STAY_BEGIN.value, TaskEnum.PROCEED.value])),
        )
        # 首次排队尚无 Trace 时也要防重复，但不能把排队状态作为测试结论。
        queued = TestCenterQuerySelector.test_suite_details().filter(
            type=TestCaseTypeEnum.API.value, case_id=OuterRef('pk'),
            api_case_release_id__isnull=False, status=TaskEnum.STAY_BEGIN.value,
        ).filter(
            Q(api_case_release_id=OuterRef('list_version_id'))
            | Q(case_id__in=ids, api_case_release__status=ApiCaseReleaseStatusEnum.FROZEN.value),
        ).exclude(test_suite__status=TaskEnum.STOPPED.value).order_by('-update_time', '-id')
        if test_env is not None:
            queued = queued.filter(test_env=test_env)
        return queryset.annotate(
            list_active=Case(When(Exists(queued), then=Value(True)),
                             default=F('list_active'), output_field=BooleanField()))

    @staticmethod
    def with_trace_status(queryset, *, include_queued=False):
        # 明细重试时会复用 ID；只接受本轮派发时间不晚于 Trace 开始时间的明细状态。
        queryset = queryset.annotate(_report_trace_attempt=Cast(KeyTextTransform('report_attempt', 'summary'), IntegerField()))
        details = TestCenterQuerySelector.test_suite_details().filter(
            id=OuterRef('test_suite_detail_id'), test_suite_id=OuterRef('test_suite_id'),
            case_id=OuterRef('case_id'), test_env=OuterRef('test_env'),
            type=TestCaseTypeEnum.API.value,
        ).annotate(
            dispatched_at=Cast(KeyTextTransform('dispatch_started_at', KeyTextTransform('meta', 'summary_data')), DateTimeField())
        ).filter(Q(dispatched_at__isnull=True) | Q(dispatched_at__lte=OuterRef('started_at'))).filter(
            retry=Coalesce(OuterRef('_report_trace_attempt'), F('retry'), output_field=IntegerField()),
        ).annotate(
            control_phase=KeyTextTransform.from_lookup('summary_data__meta__execution_control__phase'),
            public_status=Case(
                When(test_suite__status=TaskEnum.STOPPED.value, then=Value(TaskEnum.STOPPED.value)),
                When(Q(status=TaskEnum.INFRASTRUCTURE_BLOCKED.value) | Q(
                    summary_data__meta__execution_control__phase=ReportExecutionPhaseEnum.INFRASTRUCTURE_BLOCKED.value),
                    then=Value(TaskEnum.FAIL.value)),
                default=F('status'), output_field=IntegerField()),
        )
        if not include_queued:
            details = details.exclude(status=TaskEnum.STAY_BEGIN.value)
        results = ExecutionResultAccessSelector.api_trace_results().filter(
            trace_id=OuterRef('trace_id'), target_id=OuterRef('case_id'), test_env=OuterRef('test_env'),
        ).exclude(status__isnull=True).order_by('-id')
        return queryset.annotate(_source_status=Coalesce(Subquery(details.values('public_status')[:1]),
            Subquery(results.values('status')[:1]),
            Case(When(Q(summary__infrastructure_blocked=True) | Q(
                    summary__execution_control__phase=ReportExecutionPhaseEnum.INFRASTRUCTURE_BLOCKED.value),
                      then=Value(TaskEnum.FAIL.value)),
                 When(summary__status__in=[item.value for item in TaskEnum],
                      then=Cast(KeyTextTransform('status', 'summary'), IntegerField())),
                 default=F('status'), output_field=IntegerField()), output_field=IntegerField()),
            report_phase=Subquery(details.values('control_phase')[:1], output_field=CharField()),
            report_detail_id=Subquery(details.values('id')[:1]),
            report_finished_at=Subquery(details.exclude(status__in=[TaskEnum.STAY_BEGIN.value,
                TaskEnum.PROCEED.value]).values('update_time')[:1])).annotate(display_status=Case(
                    When(_source_status=TaskEnum.INFRASTRUCTURE_BLOCKED.value, then=Value(TaskEnum.FAIL.value)),
                    default=F('_source_status'), output_field=IntegerField()))

    @staticmethod
    def token(row):
        return f'{row.list_version}:{row.list_version_id or row.list_fingerprint}'

    @classmethod
    def version_results(cls, case_id, test_env, *, user):
        from src.apps.auto_api.selectors.case_configuration import ApiCaseConfigurationSelector
        queryset = ApiCaseConfigurationSelector.scoped_cases([case_id], user)
        if not queryset.exists():
            return None
        releases = list(ApiCaseRelease.objects.filter(api_case_id=case_id, status__in=[
            ApiCaseReleaseStatusEnum.PREPUBLISHED.value, ApiCaseReleaseStatusEnum.PUBLISHED.value,
        ]).order_by('-id').values('id', 'version_no', 'status'))
        items = []
        environments = list(EnvironmentEnum.default_obj()) if test_env is None else [test_env]
        for version in ('unpublished', 'prepublished', 'published'):
            release = next((row for row in releases if row['status'] == version), None)
            if version != 'unpublished' and release is None:
                continue
            release = release or {}
            results = cls.collect_batch([case_id], test_env, version=version,
                release_id=release.get('id'), by_environment=True)
            label = ('未发布（编辑态）' if version == 'unpublished' else
                     f"预发布 #{release['id']}" if version == 'prepublished' else
                     f"已发布 V{release['version_no']}")
            recorded_environments = (environment for _, environment in results)
            for environment in dict.fromkeys([*environments, *recorded_environments]):
                result = results.get((case_id, environment), {
                    'status': None, 'trace_id': None, 'started_at': None, 'release_id': release.get('id'),
                    'is_active': False,
                })
                items.append({**result, 'test_env': environment, 'publication_status': version, 'label': label})
        return items

    @classmethod
    def presentation(cls, row, test_env):
        result_release = getattr(row, 'list_result_release', None)
        state = (ResultState.EXECUTED.value if row.list_status is not None else
                 ResultState.NEEDS_VALIDATION.value if row.list_version == 'unpublished' and row.list_has_history
                 else ResultState.NOT_RUN.value)
        return {'status': row.list_status, 'state': state, 'trace_id': row.list_trace_id,
                'is_active': getattr(row, 'list_active', False),
                'phase': getattr(row, 'list_phase', None),
                'release_id': int(result_release) if str(result_release).isdigit() else row.list_version_id,
                'test_env': row.list_result_env,
                'started_at': row.list_started_at.isoformat() if row.list_started_at else None,
                'version_token': cls.token(row)}

    @staticmethod
    def filter_results(queryset, values):
        condition = Q(pk__in=[])
        for value in values:
            if value == ResultState.NOT_RUN.value:
                condition |= Q(list_status__isnull=True) & ~Q(list_version='unpublished', list_has_history=True)
            elif value == ResultState.NEEDS_VALIDATION.value:
                condition |= Q(list_status__isnull=True, list_version='unpublished', list_has_history=True)
            elif str(value).isdigit():
                condition |= (Q(list_status=int(value)) | Q(list_status__isnull=True)
                              if int(value) == TaskEnum.STAY_BEGIN.value else Q(list_status=int(value)))
        return queryset.filter(condition)
