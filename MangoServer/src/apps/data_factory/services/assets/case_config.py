# -*- coding: utf-8 -*-

from django.db import transaction
from django.utils import timezone
from pydantic import ValidationError

from src.apps.auto_api.models import ApiCaseDetailedParameter
from src.apps.auto_api.services.api_case.mutation import ApiCaseAggregateMutationService
from src.apps.data_factory.enums import DataFactoryCaseSourceTypeEnum
from src.apps.data_factory.enums import DataFactoryTemplateUsageScopeEnum
from src.apps.data_factory.exceptions import DATA_FACTORY_CONFIG_INVALID, DataFactoryError
from src.apps.data_factory.models import DataFactoryCaseConfig
from src.apps.data_factory.schemas.configuration import validate_data_factory_scene_overrides
from src.common.database import ModelMutationValidationError, save_model


class DataFactoryCaseConfigService:
    """API/UI 用例数据工厂绑定配置的统一业务入口。"""

    API_SOURCE_TYPES = (DataFactoryCaseSourceTypeEnum.API_CASE.value,
                        DataFactoryCaseSourceTypeEnum.API_CASE_PARAMETER.value)

    @staticmethod
    def api_case_id(source_type: int, source_id: int) -> int | None:
        if source_type == DataFactoryCaseSourceTypeEnum.API_CASE.value:
            return source_id
        if source_type == DataFactoryCaseSourceTypeEnum.API_CASE_PARAMETER.value:
            return ApiCaseDetailedParameter.objects.filter(id=source_id).values_list(
                "case_detailed__release__api_case_id",
                flat=True,
            ).first()
        return None

    @classmethod
    def create(
            cls,
            payload: dict,
            update_user_id: int | None = None,
            source: str = "page",
    ) -> DataFactoryCaseConfig:
        data = dict(payload)
        expected = data.pop('expected_update_time', None)
        release_id = data.pop('release_id', None)
        data.pop('api_case_release', None)
        data = cls._normalize(data)
        if update_user_id is not None:
            data["update_user"] = update_user_id

        def save(version=None):
            if version is not None:
                if data['source_type'] == DataFactoryCaseSourceTypeEnum.API_CASE_PARAMETER.value:
                    if not ApiCaseDetailedParameter.objects.filter(pk=data['source_id'],
                            case_detailed__release_id=version.id).exists():
                        raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=('场景不属于当前草稿',))
                data['api_case_release'] = version.id
            try:
                return save_model(DataFactoryCaseConfig, data)
            except ModelMutationValidationError as error:
                raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=(error.errors,)) from error

        case_id = cls.api_case_id(data.get("source_type"), data.get("source_id"))
        if data.get('source_type') in cls.API_SOURCE_TYPES and not case_id:
            raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=('API 用例或场景不存在',))
        if case_id is not None:
            return ApiCaseAggregateMutationService.mutate(
                case_id,
                release_id=release_id,
                expected_update_time=expected,
                action="bind_data_factory",
                operation=save,
                operator_id=update_user_id,
                source=source,
                refresh_case_flow=False,
            )
        with transaction.atomic():
            return save()

    @classmethod
    def update(
            cls,
            config_id: int,
            payload: dict,
            update_user_id: int | None = None,
            source: str = "page",
    ) -> DataFactoryCaseConfig:
        config = DataFactoryCaseConfig.objects.get(id=config_id)
        data = dict(payload)
        expected = data.pop('expected_update_time', None)
        data.pop('release_id', None)
        data.pop('api_case_release', None)
        data.pop('case', None)
        for field in ('source_type', 'source_id'):
            if field in data and str(data[field]) != str(getattr(config, field)):
                raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=('不能修改配置的所属用例或场景',))
        if update_user_id is not None:
            data["update_user"] = update_user_id

        def save(_=None):
            locked_config = DataFactoryCaseConfig.objects.select_for_update().get(id=config_id)
            try:
                return save_model(
                    DataFactoryCaseConfig,
                    cls._normalize(data, locked_config),
                    instance=locked_config,
                    partial=True,
                )
            except ModelMutationValidationError as error:
                raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=(error.errors,)) from error

        case_id = cls.api_case_id(config.source_type, config.source_id)
        if config.source_type in cls.API_SOURCE_TYPES:
            if case_id is None or config.api_case_release_id is None:
                raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=('配置未绑定 API 用例版本',))
            return ApiCaseAggregateMutationService.mutate(
                case_id,
                release_id=config.api_case_release_id,
                expected_update_time=expected,
                action="update_data_factory",
                operation=save,
                operator_id=update_user_id,
                source=source,
                refresh_case_flow=False,
            )
        with transaction.atomic():
            return save()

    @classmethod
    @transaction.atomic
    def sort(
            cls,
            source_type: int,
            items: list[dict],
            update_user_id: int | None = None,
            source: str = "page",
            expected_update_time=None,
    ) -> list[dict]:
        requested_updates = []
        for item in items:
            config_id = item.get("config_id") or item.get("id")
            sort = item.get("sort")
            if config_id is None or sort is None:
                continue
            requested_updates.append({"config_id": config_id, "sort": sort})

        configs = {
            str(config.id): config
            for config in DataFactoryCaseConfig.objects.filter(
                id__in=[item["config_id"] for item in requested_updates],
                source_type=source_type,
            )
        }
        updates_by_case: dict[tuple[int | None, int | None], list[dict]] = {}
        for item in requested_updates:
            config = configs.get(str(item["config_id"]))
            if config is None:
                continue
            case_id = cls.api_case_id(config.source_type, config.source_id)
            if config.source_type in cls.API_SOURCE_TYPES and (case_id is None or config.api_case_release_id is None):
                raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=('配置未绑定 API 用例版本',))
            updates_by_case.setdefault((case_id, config.api_case_release_id), []).append(item)
        if source_type in cls.API_SOURCE_TYPES and len(updates_by_case) > 1:
            raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=('只能排序同一个 API 用例草稿的配置',))

        def apply_updates(case_updates: list[dict]):
            for update in case_updates:
                values = {"sort": update["sort"], "update_time": timezone.now()}
                if update_user_id is not None:
                    values["update_user_id"] = update_user_id
                DataFactoryCaseConfig.objects.select_for_update().filter(
                    id=update["config_id"],
                    source_type=source_type,
                ).update(**values)

        for (case_id, release_id), case_updates in updates_by_case.items():
            if case_id is None:
                apply_updates(case_updates)
                continue
            ApiCaseAggregateMutationService.mutate(
                case_id,
                release_id=release_id,
                expected_update_time=expected_update_time,
                action="sort_data_factory",
                operation=lambda _, values=case_updates: apply_updates(values),
                operator_id=update_user_id,
                source=source,
                refresh_case_flow=False,
            )
        return [item for values in updates_by_case.values() for item in values]

    @classmethod
    def delete_api_config(cls, config, *, expected_update_time, operator_id):
        case_id = cls.api_case_id(config.source_type, config.source_id)
        if case_id is None or config.api_case_release_id is None:
            raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=('配置未绑定 API 用例版本',))
        ApiCaseAggregateMutationService.mutate(
            case_id, release_id=config.api_case_release_id, expected_update_time=expected_update_time,
            action='delete_data_factory', operation=lambda _: config.delete(),
            operator_id=operator_id, refresh_case_flow=False,
        )

    @staticmethod
    def _normalize(data: dict, instance: DataFactoryCaseConfig | None = None) -> dict:
        normalized = dict(data)
        if normalized.get("cleanup_strategy") == "":
            normalized["cleanup_strategy"] = None
        if normalized.get("case") is not None and normalized.get("source_id") is None:
            normalized["source_id"] = normalized.pop("case")
        source_type = normalized.get("source_type", instance.source_type if instance else None)
        if source_type not in DataFactoryCaseSourceTypeEnum.obj():
            raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=("用例来源类型不正确",))
        source_id = normalized.get("source_id", instance.source_id if instance else None)
        if not source_id:
            raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=("用例ID不能为空",))
        template_id = normalized.get("template", instance.template_id if instance else None)
        if template_id:
            from src.apps.data_factory.models import DataFactoryTemplate
            template = DataFactoryTemplate.objects.filter(id=template_id).first()
            if template and template.usage_scope == DataFactoryTemplateUsageScopeEnum.INTERNAL.value:
                raise DataFactoryError(
                    DATA_FACTORY_CONFIG_INVALID,
                    value=("仅场景内部引用用途的场景模板不能绑定到用例",),
                )
        overrides = normalized.get(
            "field_overrides",
            instance.field_overrides if instance else {},
        )
        try:
            normalized["field_overrides"] = validate_data_factory_scene_overrides(overrides or {})
        except (ValidationError, ValueError) as error:
            raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=(str(error),)) from error
        return normalized
