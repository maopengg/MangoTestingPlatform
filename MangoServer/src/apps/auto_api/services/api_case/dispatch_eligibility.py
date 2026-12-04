from src.apps.auto_api.models import ApiCase


class ApiDispatchEligibilityService:
    @staticmethod
    def lock_case(case_id):
        """领取、删除、取消发布共享 Case 行锁；调用者必须在事务内。"""
        return ApiCase.objects.select_for_update().filter(id=case_id).only('id').first()
