from copy import deepcopy

from django.db import transaction
from mangotools.enums import StatusEnum
from pydantic import ValidationError

from src.apps.data_factory.exceptions import (
    DATA_FACTORY_CONFIG_INVALID,
    DATA_FACTORY_ENTITY_NAME_TEMPLATE_DUPLICATED,
    DATA_FACTORY_FIELD_INVALID,
    DATA_FACTORY_MODULE_ENTITY_INVALID,
    DATA_FACTORY_PROJECT_PRODUCT_ENTITY_INVALID,
    DATA_FACTORY_PROJECT_PRODUCT_MODULE_INVALID,
    DATA_FACTORY_SCENARIO_MODULE_TEMPLATE_BINDING_INVALID,
    DATA_FACTORY_TEMPLATE_NOT_FOUND,
    DataFactoryError,
)
from src.apps.data_factory.models import DataFactoryEntity, DataFactoryTemplate, DataFactoryTemplateItem
from src.apps.data_factory.schemas.configuration import (
    DataFactoryFieldOverrideRules,
    DataFactoryOutputConfig,
    DataFactoryPostInsertUpdates,
)
from src.apps.data_factory.services.assets.template import DataFactoryTemplateService
from src.apps.test_center.selectors.querysets import TestCenterQuerySelector
from src.common.database import ModelMutationValidationError, save_model


class DataFactoryTemplateMutationService:
    @classmethod
    @transaction.atomic
    def create(cls, payload: dict, *, operator_id: int | None = None) -> DataFactoryTemplate:
        data, items = cls._validated_payload(payload, operator_id=operator_id)
        target_status = data.pop("status", StatusEnum.SUCCESS.value)
        data["status"] = StatusEnum.FAIL.value
        data.pop("config_status", None)
        try:
            instance = save_model(DataFactoryTemplate, data)
        except ModelMutationValidationError as error:
            raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=(error.errors,)) from error
        cls._sync_after_save(instance, items)
        instance = DataFactoryTemplateService.finish_configuration_save(
            instance, before=None, previous_status=StatusEnum.FAIL.value,
            target_status=target_status, operator_id=operator_id,
        )
        return instance

    @classmethod
    @transaction.atomic
    def update(cls, template_id: int, payload: dict, *, operator_id: int | None = None) -> DataFactoryTemplate:
        instance = DataFactoryTemplate.objects.select_for_update().get(id=template_id)
        before = DataFactoryTemplateService.configuration_snapshot(instance)
        previous_status = instance.status
        data, items = cls._validated_payload(payload, instance=instance, operator_id=operator_id)
        target_status = data.pop("status", previous_status)
        data.pop("config_status", None)
        try:
            instance = save_model(DataFactoryTemplate, data, instance=instance, partial=True)
        except ModelMutationValidationError as error:
            raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=(error.errors,)) from error
        cls._sync_after_save(instance, items)
        instance = DataFactoryTemplateService.finish_configuration_save(
            instance, before=before, previous_status=previous_status,
            target_status=target_status, operator_id=operator_id,
        )
        return instance

    @staticmethod
    @transaction.atomic
    def copy(
            template_id: int, *, name: str | None = None, operator_id: int | None = None, test_env=None,
    ) -> DataFactoryTemplate:
        source = DataFactoryTemplate.objects.select_for_update().get(id=template_id)
        target = DataFactoryTemplate.objects.create(
            project_product_id=source.project_product_id,
            module_id=source.module_id,
            entity_id=source.entity_id,
            name=name or f"{source.name}_副本",
            description=source.description,
            field_overrides=deepcopy(source.field_overrides),
            output_config=deepcopy(source.output_config),
            post_insert_updates=deepcopy(source.post_insert_updates or []),
            cleanup_resources=deepcopy(source.cleanup_resources or []),
            cleanup_strategy=source.cleanup_strategy,
            is_default=False,
            usage_scope=source.usage_scope,
            status=StatusEnum.FAIL.value,
        )
        for item in source.items.all():
            DataFactoryTemplateItem.objects.create(
                template=target, child_template_id=item.child_template_id, name=item.name,
                sort=item.sort, field_overrides=deepcopy(item.field_overrides or {}),
            )
        if source.status == StatusEnum.SUCCESS.value:
            target = DataFactoryTemplateService.set_status(
                target.id, StatusEnum.SUCCESS.value, update_user_id=operator_id, test_env=test_env,
            )
        return target

    @staticmethod
    @transaction.atomic
    def sync_fields(template_id: int, *, operator_id: int | None = None) -> DataFactoryTemplate:
        template = DataFactoryTemplate.objects.select_for_update().get(id=template_id)
        template.field_overrides = {}
        template.update_user_id = operator_id
        template.save(update_fields=["field_overrides", "update_user", "update_time"])
        DataFactoryTemplateItem.objects.filter(template=template).update(
            field_overrides={}, update_user_id=operator_id,
        )
        DataFactoryTemplateService.mark_configuration_pending(template)
        return template

    @staticmethod
    @transaction.atomic
    def delete(template_id: int) -> None:
        from src.apps.data_factory.services.assets.template_deletion import DataFactoryTemplateDeletionService

        DataFactoryTemplateDeletionService.delete_many([template_id])

    @classmethod
    def _validated_payload(
            cls,
            payload: dict,
            *,
            instance: DataFactoryTemplate | None = None,
            operator_id: int | None = None,
    ) -> tuple[dict, list | None]:
        data = dict(payload)
        data.pop("id", None)
        for relation in ("project_product", "module", "entity", "update_user"):
            if relation in data:
                data[relation] = getattr(data[relation], "pk", data[relation])
        items = data.pop("items", None)
        project_product_id = data.get("project_product", instance.project_product_id if instance else None)
        module_id = data.get("module", instance.module_id if instance else None)
        entity_id = data.get("entity", instance.entity_id if instance else None)
        name = data.get("name", instance.name if instance else None)
        if not module_id:
            raise DataFactoryError(DATA_FACTORY_SCENARIO_MODULE_TEMPLATE_BINDING_INVALID)
        module = TestCenterQuerySelector.product_module().get(id=module_id)
        entity = DataFactoryEntity.objects.get(id=entity_id)
        if module.project_product_id != project_product_id:
            raise DataFactoryError(DATA_FACTORY_PROJECT_PRODUCT_MODULE_INVALID)
        if entity.project_product_id != project_product_id:
            raise DataFactoryError(DATA_FACTORY_PROJECT_PRODUCT_ENTITY_INVALID)
        if entity.module_id and entity.module_id != module_id:
            raise DataFactoryError(DATA_FACTORY_MODULE_ENTITY_INVALID)
        duplicated = DataFactoryTemplate.objects.filter(entity_id=entity_id, name=name)
        if instance:
            duplicated = duplicated.exclude(id=instance.id)
        if duplicated.exists():
            raise DataFactoryError(DATA_FACTORY_ENTITY_NAME_TEMPLATE_DUPLICATED, value=(name,))
        try:
            if 'cleanup_resources' in data:
                from src.apps.data_factory.services.cleanup.cleanup_resource import DataFactoryCleanupResourceService
                data['cleanup_resources'] = DataFactoryCleanupResourceService.normalize(
                    data['cleanup_resources'], entity=entity, project_product_id=project_product_id,
                )
            if "field_overrides" in data:
                data["field_overrides"] = DataFactoryFieldOverrideRules.model_validate(
                    data.get("field_overrides") or {},
                ).model_dump()
            if "output_config" in data:
                data["output_config"] = DataFactoryOutputConfig.model_validate(
                    data.get("output_config") or [],
                ).model_dump()
            if "post_insert_updates" in data:
                data["post_insert_updates"] = DataFactoryPostInsertUpdates.model_validate(
                    data.get("post_insert_updates") or [],
                ).model_dump()
        except ValidationError as error:
            raise DataFactoryError(DATA_FACTORY_FIELD_INVALID, value=(error,)) from error
        if items is not None:
            validated_items = []
            for index, item in enumerate(items):
                try:
                    overrides = DataFactoryFieldOverrideRules.model_validate(
                        item.get("field_overrides") or {},
                    ).model_dump()
                except ValidationError as error:
                    raise DataFactoryError(
                        DATA_FACTORY_FIELD_INVALID,
                        value=(f"关联模板第 {index + 1} 项 field_overrides：{error}",),
                    ) from error
                validated_items.append({**item, "field_overrides": overrides})
            items = validated_items
        if operator_id is not None:
            data["update_user"] = operator_id
        return data, items

    @classmethod
    def _sync_after_save(cls, instance: DataFactoryTemplate, items: list | None) -> None:
        if instance.is_default:
            DataFactoryTemplate.objects.filter(
                entity_id=instance.entity_id,
                is_default=True,
            ).exclude(id=instance.id).update(is_default=False)
        if items is not None:
            cls._sync_items(instance, items)

    @staticmethod
    def _sync_items(instance: DataFactoryTemplate, items: list) -> None:
        keep_ids = []
        for index, raw_item in enumerate(items or []):
            data = dict(raw_item)
            item_id = data.pop("id", None)
            child_id = data.get("child_template")
            child = DataFactoryTemplate.objects.filter(id=getattr(child_id, "pk", child_id)).first()
            if child is None:
                raise DataFactoryError(DATA_FACTORY_TEMPLATE_NOT_FOUND)
            if child.id == instance.id:
                raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=("场景模板不能关联自身",))
            if child.project_product_id != instance.project_product_id:
                raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=("关联模板必须属于同一个项目/产品",))
            data["child_template"] = child.id
            data["template"] = instance.id
            if data.get("sort") is None:
                data["sort"] = index
            if not data.get("name"):
                data["name"] = child.name
            if instance.update_user_id and not data.get("update_user"):
                data["update_user"] = instance.update_user_id
            item = DataFactoryTemplateItem.objects.filter(id=item_id, template=instance).first() if item_id else None
            if item_id and item is None:
                raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=("关联模板不存在或不属于当前场景模板",))
            try:
                item = save_model(
                    DataFactoryTemplateItem,
                    data,
                    instance=item,
                    partial=item is not None,
                )
            except ModelMutationValidationError as error:
                raise DataFactoryError(DATA_FACTORY_CONFIG_INVALID, value=(error.errors,)) from error
            keep_ids.append(item.id)
        DataFactoryTemplateItem.objects.filter(template=instance).exclude(id__in=keep_ids).delete()
