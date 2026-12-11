"""Transactional copying for API case parameters."""

from django.forms import model_to_dict

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.models import ApiCaseDetailedParameter
from src.apps.auto_api.schemas.case_schema import merge_scenario_protocol_config
from src.apps.auto_api.services.api_case.mutation import ApiCaseAggregateMutationService
from src.apps.auto_api.services.api_case.parameter_validation import ApiCaseParameterValidationService
from src.apps.data_factory.enums import DataFactoryCaseSourceTypeEnum
from src.apps.data_factory.models import DataFactoryCaseConfig
from src.common.database import ModelMutationValidationError, save_model
from src.common.exceptions import SAVE_VALIDATION_FAILED


class ApiCaseParameterCopyService:
    @classmethod
    def copy(
            cls,
            source_id: int,
            overrides: dict,
            *,
            expected_update_time,
            operator_id: int | None = None,
    ) -> ApiCaseDetailedParameter:
        source = ApiCaseDetailedParameter.objects.select_related("case_detailed").get(id=source_id)

        def perform(_):
            locked = ApiCaseDetailedParameter.objects.select_for_update().get(id=source_id)
            payload = model_to_dict(locked)
            payload.pop("id", None)
            payload.update(
                name=overrides.get("name") or f"(副本){locked.name}",
                error_retry=overrides.get("error_retry"),
                retry_interval=overrides.get("retry_interval"),
                allow_failure=(
                    bool(overrides.get("allow_failure"))
                    if "allow_failure" in overrides
                    else locked.allow_failure
                ),
                is_test_point=(overrides['is_test_point'] is True if 'is_test_point' in overrides
                               else getattr(locked, 'is_test_point', False) is True),
                body_config=merge_scenario_protocol_config(
                    payload.get("body_config"),
                    protocol_expectation=overrides.get("protocol_expectation"),
                ),
            )
            payload = ApiCaseParameterValidationService.validate(payload)
            try:
                copied = save_model(ApiCaseDetailedParameter, payload)
            except ModelMutationValidationError as error:
                raise AutoApiError(SAVE_VALIDATION_FAILED, value=(error.errors,)) from error
            cls._copy_data_factory_configs(locked, copied, operator_id)
            return copied

        return ApiCaseAggregateMutationService.mutate(
            source.case_detailed.release.api_case_id,
            release_id=source.case_detailed.release_id,
            action="copy_parameter",
            operation=perform,
            operator_id=operator_id,
            expected_update_time=expected_update_time,
            source="page",
        )

    @staticmethod
    def _copy_data_factory_configs(source, target, operator_id: int | None) -> None:
        from src.apps.auto_api.services.api_case.version import ApiCaseVersionService
        source_type = DataFactoryCaseSourceTypeEnum.API_CASE_PARAMETER.value
        for config in DataFactoryCaseConfig.objects.filter(
                source_type=source_type,
                source_id=source.id,
                api_case_release_id=source.case_detailed.release_id,
        ).order_by("id"):
            payload = ApiCaseVersionService.row_values(config, {'id', 'create_time', 'update_time', 'update_user'})
            payload.update(source_id=target.id, update_user_id=operator_id)
            DataFactoryCaseConfig.objects.create(**payload)


__all__ = ["ApiCaseParameterCopyService"]
