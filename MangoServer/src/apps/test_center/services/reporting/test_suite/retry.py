from django.db import transaction
from django.utils import timezone
from mangotools.enums import TaskEnum
from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum
from src.apps.auto_api.exceptions import API_VERSION_CASE_VERSION_EXECUTION_INVALID, AutoApiError
from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService

from src.apps.task_center.services.selection.api_concurrency import ApiConcurrencyService
from src.apps.test_center.enums import TestCaseTypeEnum
from src.apps.test_center.enums.environment import EnvironmentEnum
from src.apps.test_center.exceptions import (
    TEST_ENVIRONMENT_INVALID,
    TEST_REPORT_NOT_FOUND,
    TEST_REPORT_RETRY_PARAMETER_GROUP_UNAVAILABLE,
    TEST_REPORT_RETRY_RUNNING,
    TEST_REPORT_EVALUATION_OPERATION_UNSUPPORTED,
    TEST_REPORT_INFRASTRUCTURE_REVIEW_REQUIRED,
    TEST_REPORT_INFRASTRUCTURE_REVIEW_STALE,
    TEST_REPORT_INFRASTRUCTURE_RESOURCES_UNREADY,
    TestCenterError,
)
from src.apps.test_center.models import TestSuite, TestSuiteDetails
from src.apps.test_center.services.reporting.test_suite.detail_result import TestSuiteExecutionResultService
from src.apps.test_center.services.reporting.api_counting import ApiReportCountingService


class TestSuiteRetryService:
    @staticmethod
    def ensure_infrastructure_reviewed(detail, *, confirmed=False):
        from src.apps.test_center.services.reporting.test_suite.recovery import ReportRecoveryService
        control = ReportRecoveryService.read(detail.summary_data)
        if control:
            if not ReportRecoveryService.resources_ready(detail, control):
                raise TestCenterError(TEST_REPORT_INFRASTRUCTURE_RESOURCES_UNREADY)
            return
        from src.apps.test_center.services.reporting.test_suite.infrastructure import TestSuiteInfrastructureService
        if (getattr(detail, 'status', None) == TaskEnum.INFRASTRUCTURE_BLOCKED.value
                or TestSuiteInfrastructureService.is_blocked(detail.summary_data)):
            control = (detail.summary_data or {}).get('meta', {}).get('execution_control', {})
            from src.apps.data_factory.services.governance.infrastructure import DatasourceInfrastructureService
            # 人工核查不是永久通行证；重试前名额、清理状态变化仍须拒绝重放。
            if control.get('requires_review', True) and not confirmed:
                raise TestCenterError(TEST_REPORT_INFRASTRUCTURE_REVIEW_REQUIRED)
            if control.get('attempt', detail.retry) != detail.retry:
                raise TestCenterError(TEST_REPORT_INFRASTRUCTURE_REVIEW_STALE)
            if not DatasourceInfrastructureService.cleanup_review_ready(detail.id, detail.retry):
                raise TestCenterError(TEST_REPORT_INFRASTRUCTURE_RESOURCES_UNREADY)

    @staticmethod
    def ensure_retry_supported(details):
        if any(getattr(detail, 'type', None) == TestCaseTypeEnum.EVALUATION.value for detail in details):
            raise TestCenterError(TEST_REPORT_EVALUATION_OPERATION_UNSUPPORTED)

    @classmethod
    @transaction.atomic
    def retry_failed(cls, test_suite_id: int, *, confirm_infrastructure_retry=False, user=None) -> int:
        suite = TestSuite.objects.select_for_update().filter(id=test_suite_id).first()
        if suite is None or getattr(suite, 'retained_summary', None):
            raise TestCenterError(TEST_REPORT_NOT_FOUND)
        details = list(TestSuiteDetails.objects.select_for_update().filter(test_suite_id=suite.id))
        cls.ensure_retry_supported(details)
        active = (TaskEnum.STAY_BEGIN.value, TaskEnum.PROCEED.value)
        if suite.status in active or any(detail.status in active for detail in details):
            raise TestCenterError(TEST_REPORT_RETRY_RUNNING)
        # API 场景可能整体通过但仍有失败计数，重试其所属执行项，不拆散场景步骤。
        failed = [detail for detail in details if not detail.is_excluded and (
            detail.status in (TaskEnum.FAIL.value, TaskEnum.INFRASTRUCTURE_BLOCKED.value) or detail.fail > 0)]
        if not failed:
            return 0
        for detail in failed:
            cls.retry_detail(detail.id, confirm_infrastructure_retry=confirm_infrastructure_retry, user=user)
        retried = TestSuiteDetails.objects.filter(id__in=[detail.id for detail in failed],
            status=TaskEnum.STAY_BEGIN.value).count()
        if retried:
            TestSuite.objects.filter(id=suite.id).update(status=TaskEnum.STAY_BEGIN.value, update_time=timezone.now())
        return retried

    @staticmethod
    def refresh_current_api_release(detail: TestSuiteDetails) -> None:
        if detail.type != TestCaseTypeEnum.API.value:
            return
        release = ApiCaseVersionService.single(detail.case_id, ApiCaseReleaseStatusEnum.PUBLISHED.value, required=False)
        if release is None:
            raise AutoApiError(API_VERSION_CASE_VERSION_EXECUTION_INVALID)
        version = ApiCaseVersionSelector.versions().get(pk=release.pk)

        case_name = version.api_case.name
        parameters = []
        if version.parametrize:
            groups = [
                group for group in version.parametrize
                if detail.case_name.endswith(f' - {group.get("name")}')
            ]
            if len(groups) != 1:
                raise TestCenterError(TEST_REPORT_RETRY_PARAMETER_GROUP_UNAVAILABLE, value=(detail.case_id,))
            case_name = f'{case_name} - {groups[0].get("name")}'
            parameters = groups[0].get('parametrize') or []

        metadata = ApiReportCountingService.execution_metadata(
            by_scenario=ApiReportCountingService.by_scenario(detail),
            scene_count=sum(len(step.parameters.all()) for step in version.steps.all()),
            point_ids=ApiCaseVersionSelector.point_ids(version),
        )
        detail.summary_data = {'children': None, 'meta': {**ApiReportCountingService.metadata(detail), **metadata}}
        detail.case_sum = metadata['api_test_point_count'] if metadata['api_count_by_scenario'] else 1
        detail.case_name = case_name
        detail.parametrize = parameters
        detail.api_case_release_id = version.pk
        detail.config_checksum = None

    @staticmethod
    def resolve_test_env(value, default: int) -> int:
        if value is None or value == '':
            return default
        if isinstance(value, (bool, float)):
            raise TestCenterError(TEST_ENVIRONMENT_INVALID)
        try:
            test_env = int(value)
        except (TypeError, ValueError) as error:
            raise TestCenterError(TEST_ENVIRONMENT_INVALID, error=str(error)) from error
        if test_env not in EnvironmentEnum.get_key_list():
            raise TestCenterError(TEST_ENVIRONMENT_INVALID)
        return test_env

    @classmethod
    @transaction.atomic
    def retry_all(
            cls,
            test_suite_id,
            test_env=None,
            api_concurrency_limit=None,
            concurrency_override_provided: bool = False,
            confirm_infrastructure_retry: bool = False,
            user=None,
    ) -> tuple[int, int | None]:
        test_suite = TestSuite.objects.select_for_update().filter(id=test_suite_id).first()
        if not test_suite or getattr(test_suite, 'retained_summary', None):
            raise TestCenterError(TEST_REPORT_NOT_FOUND)

        resolved_test_env = cls.resolve_test_env(test_env, test_suite.test_env)
        resolved_concurrency_limit = test_suite.api_concurrency_limit
        if concurrency_override_provided:
            resolved_concurrency_limit = ApiConcurrencyService.resolve_report_limit(
                api_concurrency_limit,
                TestCenterError,
            )
        details = list(
            TestSuiteDetails.objects.select_for_update().filter(test_suite_id=test_suite.id)
        )
        active = (TaskEnum.STAY_BEGIN.value, TaskEnum.PROCEED.value)
        if test_suite.status in active or any(detail.status in active for detail in details):
            raise TestCenterError(TEST_REPORT_RETRY_RUNNING)
        detail_ids = [detail.id for detail in details]
        cls.ensure_retry_supported(details)
        if not details:
            return resolved_test_env, resolved_concurrency_limit
        for detail in details:
            cls.ensure_infrastructure_reviewed(detail, confirmed=confirm_infrastructure_retry)
            cls.refresh_current_api_release(detail)
        now = timezone.now()
        for detail in details:
            prior_control = (detail.summary_data or {}).get('meta', {}).get('execution_control')
            detail.retry = 0
            detail.status = TaskEnum.STAY_BEGIN.value
            detail.error_message = None
            detail.push_time = None
            detail.success = 0
            detail.warning = 0
            detail.fail = 0
            detail.summary_data = ApiReportCountingService.empty_summary(detail)
            if prior_control:
                detail.summary_data = detail.summary_data or {}
                detail.summary_data.setdefault('meta', {})['retry_confirmation'] = {
                    'previous_attempt': prior_control.get('attempt'),
                    'previous_observed_at': prior_control.get('observed_at'),
                    'confirmed_at': now.isoformat(), 'confirmed_by': getattr(user, 'id', None),
                }
            detail.is_excluded = False
            detail.failure_reason = ''
            detail.failure_description = ''
            detail.test_env = resolved_test_env
            detail.update_time = now
        TestSuiteDetails.objects.bulk_update(
            details,
            [
                'retry',
                'status',
                'error_message',
                'push_time',
                'success',
                'warning',
                'fail',
                'summary_data',
                'is_excluded',
                'failure_reason',
                'failure_description',
                'test_env',
                'case_name',
                'case_sum',
                'parametrize',
                'api_case_release',
                'config_checksum',
                'update_time',
            ],
        )
        TestSuiteExecutionResultService.clear_result(detail_ids)
        TestSuite.objects.filter(id=test_suite.id).update(
            status=TaskEnum.STAY_BEGIN.value,
            test_env=resolved_test_env,
            api_concurrency_limit=resolved_concurrency_limit,
            update_time=now,
        )
        return resolved_test_env, resolved_concurrency_limit

    @classmethod
    @transaction.atomic
    def retry_detail(cls, test_suite_detail_id: int, *, confirm_infrastructure_retry=False, user=None) -> None:
        suite_id = TestSuiteDetails.objects.filter(id=test_suite_detail_id).values_list('test_suite_id', flat=True).get()
        suite = TestSuite.objects.select_for_update().get(id=suite_id)
        detail = TestSuiteDetails.objects.select_for_update().get(id=test_suite_detail_id)
        suite_stopped = suite.status == TaskEnum.STOPPED.value
        # 旧版单条重试可能已把明细置为待开始，但停止的报告无法被领取。
        if detail.status == TaskEnum.PROCEED.value or (
                detail.status == TaskEnum.STAY_BEGIN.value and not suite_stopped):
            raise TestCenterError(TEST_REPORT_RETRY_RUNNING)
        cls.ensure_infrastructure_reviewed(detail, confirmed=confirm_infrastructure_retry)
        cls.ensure_retry_supported([detail])
        cls.refresh_current_api_release(detail)
        prior_control = (detail.summary_data or {}).get('meta', {}).get('execution_control')
        detail.retry = 0
        detail.status = TaskEnum.STAY_BEGIN.value
        detail.error_message = None
        detail.push_time = None
        detail.success = 0
        detail.warning = 0
        detail.fail = 0
        detail.summary_data = ApiReportCountingService.empty_summary(detail)
        if prior_control:
            detail.summary_data = detail.summary_data or {}
            detail.summary_data.setdefault('meta', {})['retry_confirmation'] = {
                'previous_attempt': prior_control.get('attempt'),
                'previous_observed_at': prior_control.get('observed_at'),
                'confirmed_at': timezone.now().isoformat(),
                'confirmed_by': getattr(user, 'id', None),
            }
        detail.is_excluded = False
        detail.failure_reason = ''
        detail.failure_description = ''
        detail.save(update_fields=[
            'retry',
            'status',
            'error_message',
            'push_time',
            'success',
            'warning',
            'fail',
            'summary_data',
            'is_excluded',
            'failure_reason',
            'failure_description',
            'case_name',
            'case_sum',
            'parametrize',
            'api_case_release',
            'config_checksum',
            'update_time',
        ])
        TestSuiteExecutionResultService.clear_result([detail.id])
        if suite_stopped:
            suite.status = TaskEnum.STAY_BEGIN.value
            suite.save(update_fields=['status', 'update_time'])
