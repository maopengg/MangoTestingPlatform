from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum
from src.apps.auto_api.models import ApiCase, ApiCaseRelease, ApiCaseExecutionTrace


class ApiDispatchEligibilitySelector:
    @staticmethod
    def case_exists(case_id):
        return ApiCase.objects.filter(id=case_id).exists()

    @staticmethod
    def has_publication(case_id):
        # 预发布并存不会使已发布身份消失；完整性错误仍由版本解析处理。
        return ApiCaseRelease.objects.filter(api_case_id=case_id, is_current=True,
            status=ApiCaseReleaseStatusEnum.PUBLISHED.value).exists()

    @staticmethod
    def release_status(release_id):
        return ApiCaseRelease.objects.filter(id=release_id).values_list('status', flat=True).first()

    @staticmethod
    def has_report_trace(detail_id):
        # 资源清理台账和回调运行均归属于 Trace，任何历史 Trace 都保护原记录。
        return ApiCaseExecutionTrace.objects.filter(test_suite_detail_id=detail_id).exists()
