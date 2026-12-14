# -*- coding: utf-8 -*-
# @Project: 芒果测试平台
# @Description:
# @Time   : 2024-01-12 14:53
# @Author : 毛鹏
from datetime import date, datetime, time, timedelta
from hashlib import sha256

from django.core.cache import cache
from django.db.models import Count, OuterRef, Q, Subquery
from django.db.models.functions import TruncDate
from django.utils import timezone
from mangotools.enums import TaskEnum
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.viewsets import ViewSet

from src.apps.auto_api.models import (
    ApiAuthConfig,
    ApiCase,
    ApiHeaders,
    ApiInfo,
    ApiPublic,
)
from src.apps.auto_pytest.models import PytestCase, PytestProduct
from src.apps.auto_ui.models import Page, PageElement, PageSteps, UiAuthConfig, UiCase, UiPublic
from src.apps.data_factory.models import (
    DataFactoryCaseConfig,
    DataFactoryDatasourceAlias,
    DataFactoryDatasourceBinding,
    DataFactoryEntity,
    DataFactoryField,
    DataFactoryTemplate,
)
from src.apps.data_factory.models import Database
from src.apps.task_center.models import ScheduleFire
from src.apps.task_center.models import Tasks, TimeTasks
from src.apps.task_center.services.scheduling.system_job import SystemJobService
from src.apps.task_center.services.scheduling.upcoming_tasks import UpcomingTaskService
from src.apps.test_center.enums import TestCaseTypeEnum
from src.apps.test_center.models import (
    FileData,
    Project,
    ProjectProduct,
    TestObject,
    TestSuite,
    TestSuiteDetails,
)
from src.apps.test_center.services.reporting.test_suite.summary import TestSuiteSummaryService
from src.apps.test_center.services.reporting.api_counting import ApiReportCountingService
from src.apps.auto_api.selectors.test_points import ApiTestPointSelector
from src.apps.test_center.selectors.statistics import ReportStatisticsSelector
from src.apps.user.models import UserLogs, User
from src.apps.user.services.authorization.permission import PermissionMenuService, ProjectProductScopeService
from src.common.decorators.error_response import error_response
from src.common.decorators.retry import db_connection_context
from src.common.responses.response_data import ResponseData
from src.common.responses.response_msg import (
    RESPONSE_MSG_0001,
    RESPONSE_MSG_0092,
    RESPONSE_MSG_0093,
    RESPONSE_MSG_0094,
)


class IndexViews(ViewSet):
    """首页api"""
    PRODUCT_SCOPE_CACHE_ACTIONS = frozenset({
        'case_result_week_sum_v5',
        'case_run_sum_v3',
        'statistics_v5',
        'project_quality_v2',
    })

    @classmethod
    def _product_scope(cls, request: Request):
        if not hasattr(request, '_index_product_scope'):
            product_ids = cls._allowed_product_ids(request)
            request._index_product_scope = None if product_ids is None else tuple(sorted(set(product_ids)))
        return request._index_product_scope

    @staticmethod
    def _allowed_product_ids(request: Request):
        user = getattr(getattr(request, 'user', None), 'user_obj', None)
        if (
                user is None or
                PermissionMenuService.is_effective_super_admin(user) or
                ProjectProductScopeService.can_view_all_project_data(user)
        ):
            return None
        return ProjectProductScopeService.project_product_ids_for_user(user)

    @classmethod
    def _filter_project_product_queryset(cls, request: Request, queryset, field_name='project_product_id'):
        allowed_ids = cls._product_scope(request)
        if allowed_ids is None:
            return queryset
        if not allowed_ids:
            return queryset.none()
        return queryset.filter(**{f'{field_name}__in': allowed_ids})

    @classmethod
    def _index_cache_key(cls, request: Request, action_name: str) -> str:
        allowed_ids = cls._product_scope(request)
        scope_key = 'all' if allowed_ids is None else ','.join(map(str, allowed_ids))
        if action_name in cls.PRODUCT_SCOPE_CACHE_ACTIONS:
            if allowed_ids is not None:
                scope_key = sha256(scope_key.encode()).hexdigest()
            key = f'index:{action_name}:scope:{scope_key}'
        else:
            user = getattr(getattr(request, 'user', None), 'user_obj', None)
            key = f'index:{action_name}:user:{getattr(user, "id", "anonymous")}:scope:{scope_key}'
        mode = getattr(request, '_api_statistics_by_scenario', None)
        period = getattr(request, '_index_statistics_period', None)
        if period is not None:
            key = f'{key}:period:{period}'
        return f'{key}:api-test-points-v3-floor:{int(mode)}' if mode is not None else key

    @staticmethod
    def _api_statistics_mode(request):
        from src.apps.system.services.configuration.system_config import SystemConfigService
        mode = bool(SystemConfigService.get('API_REPORT_COUNT_BY_SCENARIO', default=False))
        request._api_statistics_by_scenario = mode
        return mode

    @classmethod
    def _cached_success(cls, request: Request, action_name: str, message: str, build_data):
        cached_data = cls._cached_data(request, action_name, build_data)
        return ResponseData.success(message, cached_data)

    @classmethod
    def _cached_data(cls, request: Request, action_name: str, build_data):
        from src.apps.system.services.configuration.system_config import SystemConfigService

        cache_key = cls._index_cache_key(request, action_name)
        cached_data = cache.get(cache_key)
        if cached_data is None:
            cached_data = build_data()
            timeout = SystemConfigService.get_ranged_int('HOME_OVERVIEW_CACHE_SECONDS')
            cache.set(cache_key, cached_data, timeout)
        return cached_data

    @staticmethod
    def _local_date(value):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        return value.date()

    @staticmethod
    def _current_date():
        current = timezone.now()
        if timezone.is_aware(current):
            current = timezone.localtime(current)
        return current.date()

    @staticmethod
    def _day_start(value: date):
        current = datetime.combine(value, time.min)
        if timezone.is_aware(timezone.now()):
            return timezone.make_aware(current, timezone.get_current_timezone())
        return current

    @action(methods=['get'], detail=False)
    @error_response('system')
    def case_result_week_sum(self, request: Request):
        """近四周按天、近十二周按自然周汇总执行量和通过率。"""
        with db_connection_context():
            today = self._current_date()
            weekly = request.query_params.get('weeks') == '12'
            bucket_count, bucket_days = (12, 7) if weekly else (28, 1)
            request._index_statistics_period = f'{today.isoformat()}:{bucket_count}'
            by_scenario = self._api_statistics_mode(request)
            def build_data():
                last_bucket_start = today - timedelta(days=today.weekday()) if weekly else today
                first_day = last_bucket_start - timedelta(days=(bucket_count - 1) * bucket_days)
                queryset = self._filter_project_product_queryset(
                    request,
                    TestSuiteDetails.objects.filter(
                        create_time__gte=self._day_start(first_day),
                        create_time__lt=self._day_start(today + timedelta(days=1)),
                    ),
                )
                counts = {
                    kind.value: [TestSuiteSummaryService.empty_execution_status_counts() for _ in range(bucket_count)]
                    for kind in (TestCaseTypeEnum.UI, TestCaseTypeEnum.API, TestCaseTypeEnum.PYTEST)
                }
                rows = ReportStatisticsSelector.rows(queryset,
                    ('create_time', 'type', 'case_sum', 'status', 'success', 'fail', 'warning'), by_scenario)
                for row in ApiReportCountingService.statistics_rows(rows, by_scenario):
                    row_day = self._local_date(row['create_time'])
                    bucket_index = (row_day - first_day).days // bucket_days
                    if row['type'] in counts and 0 <= bucket_index < bucket_count:
                        TestSuiteSummaryService.add_execution_status_counts(counts[row['type']][bucket_index], row)

                labels = []
                periods = []
                completed = {
                    kind: [sum(bucket[key] for key in ('success', 'fail', 'warning')) for bucket in buckets]
                    for kind, buckets in counts.items()
                }
                pass_rates = []
                for index in range(bucket_count):
                    start_day = first_day + timedelta(days=index * bucket_days)
                    end_day = min(start_day + timedelta(days=bucket_days - 1), today)
                    start_label = start_day.strftime('%m/%d')
                    labels.append(f'{start_label}-{end_day:%m/%d}' if weekly else start_label)
                    periods.append({
                        'start_date': start_day.isoformat(),
                        'end_date': end_day.isoformat(),
                    })
                    total = sum(series[index] for series in completed.values())
                    success = sum(buckets[index]['success'] for buckets in counts.values())
                    pass_rates.append(round(success / total * 100, 2) if total else None)
                return {
                    'labels': labels,
                    'periods': periods,
                    'api_count': completed[TestCaseTypeEnum.API.value],
                    'ui_count': completed[TestCaseTypeEnum.UI.value],
                    'pytest_count': completed[TestCaseTypeEnum.PYTEST.value],
                    'pass_rate': pass_rates,
                    'api_label': 'API用例',
                }

            return self._cached_success(
                request,
                'case_result_week_sum_v5',
                RESPONSE_MSG_0092,
                build_data,
            )

    @action(methods=['get'], detail=False)
    @error_response('system')
    def case_sum(self, request: Request):
        """
        获取所有用例的总数
        @param request:
        @return:
        """
        # 使用数据库连接上下文管理器确保连接被正确释放
        with db_connection_context():
            by_scenario = self._api_statistics_mode(request)
            return self._cached_success(request, 'case_sum_v3', RESPONSE_MSG_0093, lambda: [
                {'value': self._filter_project_product_queryset(request, UiCase.objects.all()).count(),
                 'name': 'UI 用例'},
                {'value': ApiTestPointSelector.total(self._filter_project_product_queryset(
                    request, ApiCase.objects.all())) if by_scenario else self._filter_project_product_queryset(
                        request, ApiCase.objects.all()).count(),
                 'name': 'API用例'},
                {'value': self._filter_project_product_queryset(
                    request,
                    PytestCase.objects.all(),
                    'project_product__project_product_id',
                ).count(),
                 'name': 'Pytest 用例'},
            ])

    @action(methods=['get'], detail=False)
    @error_response('system')
    def project_quality(self, request: Request):
        """按项目汇总近七天定时任务的执行报告质量。"""
        with db_connection_context():
            today = self._current_date()
            request._index_statistics_period = today.isoformat()
            def build_data():
                queryset = self._filter_project_product_queryset(
                    request,
                    TestSuite.objects.filter(
                        tasks_id__isnull=False,
                        create_time__gte=self._day_start(today - timedelta(days=6)),
                        create_time__lt=self._day_start(today + timedelta(days=1)),
                    ),
                )
                rows = list(queryset.order_by().values('project_product__project_id').annotate(
                    report_count=Count('id'),
                    success_count=Count(
                        'id',
                        filter=Q(status=TaskEnum.SUCCESS.value),
                    ),
                    fail_count=Count(
                        'id',
                        filter=Q(status=TaskEnum.FAIL.value),
                    ),
                    warning_count=Count(
                        'id',
                        filter=Q(status=TaskEnum.WARNING.value),
                    ),
                ))
                project_names = dict(Project.objects.filter(
                    id__in=[row['project_product__project_id'] for row in rows],
                ).order_by().values_list('id', 'name'))
                result = []
                for row in rows:
                    project_id = row['project_product__project_id']
                    if project_id not in project_names:
                        continue
                    completed = (
                            int(row['success_count'])
                            + int(row['fail_count'])
                            + int(row['warning_count'])
                    )
                    result.append({
                        'project_id': project_id,
                        'project_name': project_names[project_id],
                        'report_count': int(row['report_count']),
                        'success_count': int(row['success_count']),
                        'fail_count': int(row['fail_count']),
                        'warning_count': int(row['warning_count']),
                        'other_count': max(int(row['report_count']) - completed, 0),
                        'pass_rate': round(int(row['success_count']) / completed * 100, 2)
                        if completed else None,
                    })
                return sorted(
                    result,
                    key=lambda item: (
                        -item['report_count'],
                        -item['success_count'],
                        item['fail_count'],
                        item['project_name'],
                    ),
                )

            return self._cached_success(
                request,
                'project_quality_v2',
                RESPONSE_MSG_0092,
                build_data,
            )

    @action(methods=['get'], detail=False)
    @error_response('system')
    def case_run_sum(self, request: Request):
        """
        获取所有用例的总数
        @param request:
        @return:
        """
        # 使用数据库连接上下文管理器确保连接被正确释放
        with db_connection_context():
            by_scenario = self._api_statistics_mode(request)
            def build_data():
                end_date = self._current_date()
                start_date = end_date - timedelta(days=6)
                queryset = self._filter_project_product_queryset(
                    request,
                    TestSuiteDetails.objects.filter(
                        create_time__gte=self._day_start(start_date),
                    ),
                )
                counts = TestSuiteSummaryService.execution_status_counts_from_rows(
                    ApiReportCountingService.statistics_rows(ReportStatisticsSelector.rows(queryset,
                        ('type', 'status', 'case_sum', 'success', 'fail', 'warning'), by_scenario), by_scenario)
                )
                completed = counts['success'] + counts['fail'] + counts['warning']
                return {
                    'start_date': start_date.isoformat(),
                    'end_date': end_date.isoformat(),
                    'status_counts': counts,
                    'final_pass_rate': round(counts['success'] / completed * 100, 2)
                    if completed else None,
                    'total': sum(counts.values()),
                }

            return self._cached_success(
                request,
                'case_run_sum_v3',
                RESPONSE_MSG_0094,
                build_data,
            )

    @action(methods=['get'], detail=False)
    @error_response('system')
    def activity_level(self, request: Request):
        """
        获取最近七天的用户活跃度、访问排行和每日趋势。
        @param request:
        @return:
        """
        try:
            page = max(1, int(request.query_params.get('page', 1)))
        except (TypeError, ValueError):
            page = 1
        try:
            page_size = min(30, max(1, int(request.query_params.get('pageSize', 30))))
        except (TypeError, ValueError):
            page_size = 30

        # 使用数据库连接上下文管理器确保连接被正确释放
        with db_connection_context():
            def build_data():
                end_date = self._current_date()
                start_date = end_date - timedelta(days=6)
                logs = UserLogs.objects.filter(
                    user__isnull=False,
                    create_time__gte=self._day_start(start_date),
                )
                active_user_counts = list(
                    logs.values('user', 'user__name')
                    .annotate(total_logins=Count('id'))
                    .order_by('-total_logins', 'user')
                )
                daily_counts = {
                    item['day']: item['active_users']
                    for item in logs.annotate(day=TruncDate('create_time'))
                    .values('day')
                    .annotate(active_users=Count('user', distinct=True))
                }
                trend = []
                current_day = start_date
                while current_day <= end_date:
                    trend.append({
                        'date': current_day.strftime('%m-%d'),
                        'active_users': daily_counts.get(current_day, 0),
                    })
                    current_day += timedelta(days=1)
                active_users = logs.values('user').distinct().count()
                total_users = User.objects.count()
                return {
                    'user_ids': [item['user'] for item in active_user_counts],
                    'name': [item['user__name'] or '-' for item in active_user_counts],
                    'total_logins': [item['total_logins'] for item in active_user_counts],
                    'start_date': start_date.isoformat(),
                    'end_date': end_date.isoformat(),
                    'active_users': active_users,
                    'total_users': total_users,
                    'activity_rate': round(active_users / total_users * 100, 2)
                    if total_users else 0,
                    'visit_count': logs.count(),
                    'daily_activity': trend,
                }

            cached_data = self._cached_data(
                request,
                'activity_level_v3',
                build_data,
            )
            start = (page - 1) * page_size
            end = start + page_size
            response_data = {
                **cached_data,
                'user_ids': cached_data['user_ids'][start:end],
                'name': cached_data['name'][start:end],
                'total_logins': cached_data['total_logins'][start:end],
                'rank_total': cached_data['active_users'],
                'page': page,
                'page_size': page_size,
            }
            return ResponseData.success(RESPONSE_MSG_0092, response_data)

    @action(methods=['get'], detail=False)
    @error_response('system')
    def statistics(self, request: Request):
        """
        测试统计
        @param request:
        @return:
        """

        by_scenario = self._api_statistics_mode(request)

        def build_data():
            allowed_product_ids = self._product_scope(request)
            project_products = ProjectProduct.objects.all()
            if allowed_product_ids is not None:
                project_products = project_products.filter(id__in=allowed_product_ids)
            project_count = (
                Project.objects.count()
                if allowed_product_ids is None
                else project_products.values('project_id').distinct().count()
            )
            pytest_products = self._filter_project_product_queryset(
                request,
                PytestProduct.objects.all(),
            )
            pytest_cases = self._filter_project_product_queryset(
                request,
                PytestCase.objects.all(),
                'project_product__project_product_id',
            )
            pytest_project_counts = pytest_products.aggregate(
                projectCount=Count('pk'),
                boundProjectCount=Count('project_product_id'),
                boundProductCount=Count('project_product_id', distinct=True),
            )
            pytest_case_counts = pytest_cases.aggregate(
                caseCount=Count('pk'),
                fileCount=Count('file_path', distinct=True),
            )
            api_cases = self._filter_project_product_queryset(request, ApiCase.objects.all())
            return {
                'uiStats': {
                    'elementCount': self._filter_project_product_queryset(
                        request,
                        PageElement.objects.all(),
                        'page__project_product_id',
                    ).count(),
                    'pageCount': self._filter_project_product_queryset(
                        request, Page.objects.all()
                    ).count(),
                    'stepCount': self._filter_project_product_queryset(
                        request, PageSteps.objects.all()
                    ).count(),
                    'caseCount': self._filter_project_product_queryset(
                        request, UiCase.objects.all()
                    ).count(),
                    'publicCount': self._filter_project_product_queryset(
                        request, UiPublic.objects.all()
                    ).count(),
                    'authConfigCount': self._filter_project_product_queryset(
                        request, UiAuthConfig.objects.all()
                    ).count(),
                },
                'apiStats': {
                    'interfaceCount': self._filter_project_product_queryset(
                        request, ApiInfo.objects.all()
                    ).count(),
                    'caseCount': ApiTestPointSelector.total(api_cases) if by_scenario else api_cases.count(),
                    'publicCount': self._filter_project_product_queryset(
                        request, ApiPublic.objects.all()
                    ).count(),
                    'headerCount': self._filter_project_product_queryset(
                        request, ApiHeaders.objects.all()
                    ).count(),
                    'authConfigCount': self._filter_project_product_queryset(
                        request, ApiAuthConfig.objects.all()
                    ).count(),
                },
                'pytestStats': {
                    **pytest_project_counts,
                    **pytest_case_counts,
                },
                'dataFactoryStats': {
                    'datasourceCount': self._filter_project_product_queryset(
                        request, DataFactoryDatasourceAlias.objects.all()
                    ).count(),
                    'datasourceBindingCount': self._filter_project_product_queryset(
                        request,
                        DataFactoryDatasourceBinding.objects.all(),
                        'datasource_alias__project_product_id',
                    ).count(),
                    'entityCount': self._filter_project_product_queryset(
                        request, DataFactoryEntity.objects.all()
                    ).count(),
                    'fieldCount': self._filter_project_product_queryset(
                        request,
                        DataFactoryField.objects.all(),
                        'entity__project_product_id',
                    ).count(),
                    'templateCount': self._filter_project_product_queryset(
                        request, DataFactoryTemplate.objects.all()
                    ).count(),
                    'caseConfigCount': self._filter_project_product_queryset(
                        request,
                        DataFactoryCaseConfig.objects.all(),
                        'template__project_product_id',
                    ).count(),
                },
                'testConfigStats': {
                    'projectCount': project_count,
                    'projectProductCount': project_products.count(),
                    'databaseCount': Database.objects.count(),
                    'testObjectCount': self._filter_project_product_queryset(
                        request, TestObject.objects.all()
                    ).count(),
                    'testFileCount': self._filter_project_product_queryset(
                        request, FileData.objects.all()
                    ).count(),
                },
                'scheduledTaskStats': {
                    'taskCount': self._filter_project_product_queryset(
                        request, Tasks.objects.all()
                    ).count(),
                    'strategyCount': TimeTasks.objects.count(),
                    'fireRecordCount': ScheduleFire.objects.count(),
                    'systemJobCount': len(SystemJobService.JOBS),
                },
            }

        return self._cached_success(
            request,
            'statistics_v5',
            RESPONSE_MSG_0092,
            build_data,
        )

    @action(methods=['get'], detail=False)
    @error_response('system')
    def pending_tasks(self, request: Request):
        """获取首页待执行任务概览"""
        try:
            page = max(1, int(request.query_params.get('page') or 1))
        except (TypeError, ValueError):
            page = 1
        try:
            page_size = min(20, max(1, int(request.query_params.get('pageSize') or 20)))
        except (TypeError, ValueError):
            page_size = 20
        latest_suite = TestSuite.objects.filter(tasks_id=OuterRef('pk')).order_by(
            '-create_time',
            '-id',
        )
        task_queryset = Tasks.objects.all().annotate(
            latest_result_status=Subquery(latest_suite.values('status')[:1]),
        ).select_related(
            'project_product',
            'project_product__project',
            'case_people',
        ).prefetch_related('timing_strategies')
        queryset = self._filter_project_product_queryset(
            request,
            task_queryset,
        )
        upcoming_tasks, total = UpcomingTaskService.paginate(queryset, page, page_size)
        data = [UpcomingTaskService.serialize(item) for item in upcoming_tasks]
        return ResponseData.success(
            RESPONSE_MSG_0001,
            data,
            total,
            headers={
                'Cache-Control': 'no-store, no-cache, max-age=0, must-revalidate',
                'Pragma': 'no-cache',
                'Expires': '0',
            },
        )
