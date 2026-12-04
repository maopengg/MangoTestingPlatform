from src.apps.auto_api.models import ApiCaseDetailed


class CoverageBindingSelector:
    @staticmethod
    def case_uses_api_info(case_id: int, api_info_id: int) -> bool:
        return ApiCaseDetailed.objects.filter(case_id=case_id, api_info_id=api_info_id).exists()
