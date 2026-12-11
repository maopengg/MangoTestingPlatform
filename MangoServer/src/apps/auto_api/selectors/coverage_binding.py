from src.apps.auto_api.models import ApiCaseDetailed
from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum


class CoverageBindingSelector:
    @staticmethod
    def case_uses_api_info(case_id: int, api_info_id: int) -> bool:
        return ApiCaseDetailed.objects.filter(release__api_case_id=case_id,
            release__status=ApiCaseReleaseStatusEnum.DRAFT.value, api_info_id=api_info_id).exists()
