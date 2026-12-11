from django.db import transaction

from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum as VersionStatus
from src.apps.auto_api.models import ApiCase
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService


class ApiCaseCopyService:
    @classmethod
    @transaction.atomic
    def copy(cls, case_id: int, *, operator_id: int | None = None) -> ApiCase:
        source = ApiCaseVersionService.lock_case(case_id)
        draft = ApiCaseVersionService.single(case_id, VersionStatus.DRAFT.value)
        values = ApiCaseVersionService.row_values(source, {'id', 'create_time', 'update_time', 'update_user'})
        prefix = '(副本)'
        values['name'] = prefix + source.name[:ApiCase._meta.get_field('name').max_length - len(prefix)]
        copied = ApiCase.objects.create(update_user_id=operator_id, **values)
        ApiCaseVersionService.copy_configuration(draft, status=VersionStatus.DRAFT.value, target_case_id=copied.id)
        return copied
