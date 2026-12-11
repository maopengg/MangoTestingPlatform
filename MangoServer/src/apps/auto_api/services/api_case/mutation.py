from collections.abc import Callable
from typing import TypeVar

from django.db import transaction

from src.apps.auto_api.models import ApiCaseRelease
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService

ResultType = TypeVar('ResultType')


class ApiCaseAggregateMutationService:
    """所有草稿子配置写入共享主 Case 锁、并发检查和审计时间。"""

    @classmethod
    @transaction.atomic
    def mutate(cls, case_id, *, action, operation: Callable[[ApiCaseRelease], ResultType],
               operator_id=None, expected_update_time=None, release_id=None, source='page',
               summary=None, refresh_case_flow=True) -> ResultType:
        case = ApiCaseVersionService.lock_case(case_id)
        ApiCaseVersionService.check_expected(case, expected_update_time)
        draft = ApiCaseVersionService.editable(case_id, release_id)
        result = operation(draft)
        if refresh_case_flow:
            cls.rebuild_case_flow(draft)
        ApiCaseVersionService.touch(case, operator_id)
        return result

    @classmethod
    def rebuild_case_flow(cls, version):
        names = []
        for step in version.steps.select_related('api_info').order_by('case_sort', 'id').prefetch_related('parameters'):
            names.extend([parameter.name for parameter in step.parameters.order_by('id') if parameter.name]
                         or [step.api_info.name])
        version.case_flow = cls.compose_case_flow(names)
        version.save(update_fields=['case_flow'])
        return version

    @staticmethod
    def compose_case_flow(parameter_names):
        return f"->{'->'.join(parameter_names)}" if parameter_names else None
