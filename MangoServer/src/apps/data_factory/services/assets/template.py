from copy import deepcopy

from django.utils import timezone
from mangotools.enums import StatusEnum

from src.apps.data_factory.enums import DataFactoryTemplateConfigStatusEnum
from src.apps.data_factory.exceptions import (
    DATA_FACTORY_SCENARIO_TEMPLATE_NOT_ALLOWED,
    DataFactoryError,
)
from src.apps.data_factory.models import (
    DataFactoryEntityStatusLog,
    DataFactoryTemplate,
    DataFactoryTemplateItem,
)
from src.apps.data_factory.services.preview.preview import DataFactoryPreviewService
from src.apps.system.services.configuration.system_config import SystemConfigService


# -*- coding: utf-8 -*-


class DataFactoryTemplateService:
    """场景模板状态与配置完整性统一业务入口。"""

    @staticmethod
    def refresh_config_status(template: DataFactoryTemplate, test_env=None) -> int:
        try:
            result = DataFactoryPreviewService.preview_template(
                template_id=template.id,
                overrides=template.field_overrides or {},
                output_config=template.output_config,
                test_env=test_env,
                activation_validation=True,
            )
            config_status = (
                DataFactoryTemplateConfigStatusEnum.READY.value
                if result.get("configuration_valid", result.get("can_debug_run"))
                else DataFactoryTemplateConfigStatusEnum.INCOMPLETE.value
            )
        except Exception:
            config_status = DataFactoryTemplateConfigStatusEnum.INCOMPLETE.value
        if template.config_status != config_status:
            template.config_status = config_status
            template.save(update_fields=["config_status", "update_time"])
        return config_status

    @classmethod
    def activation_environments(cls, template: DataFactoryTemplate, test_env=None) -> list[int | None]:
        environments = set()
        bindings = template.entity.datasource_alias.datafactorydatasourcebinding_set.all()
        for binding in bindings:
            environment = binding.environment
            if environment is not None:
                environments.add(environment)
        configured_environments = SystemConfigService.get_data_factory_validation_environments()
        if configured_environments is not None:
            selected_environments = environments.intersection(configured_environments)
            return sorted(selected_environments) or configured_environments
        return sorted(environments) or [None]

    @staticmethod
    def configuration_snapshot(template: DataFactoryTemplate) -> dict:
        return {
            "entity_id": template.entity_id,
            "project_product_id": template.project_product_id,
            "field_overrides": deepcopy(template.field_overrides or {}),
            "output_config": deepcopy(template.output_config or []),
            "post_insert_updates": deepcopy(template.post_insert_updates or []),
            "items": list(template.items.order_by("sort", "id").values(
                "id", "child_template_id", "name", "sort", "field_overrides",
            )),
        }

    @staticmethod
    def mark_configuration_pending(template: DataFactoryTemplate) -> set[int]:
        affected = {template.id}
        frontier = {template.id}
        while frontier:
            frontier = set(DataFactoryTemplateItem.objects.filter(
                child_template_id__in=frontier,
            ).values_list("template_id", flat=True)) - affected
            affected.update(frontier)
        DataFactoryTemplate.objects.filter(id__in=affected).update(
            config_status=DataFactoryTemplateConfigStatusEnum.INCOMPLETE.value,
            update_time=timezone.now(),
        )
        template.config_status = DataFactoryTemplateConfigStatusEnum.INCOMPLETE.value
        return affected

    @classmethod
    def finish_configuration_save(
            cls, template: DataFactoryTemplate, *, before: dict | None,
            previous_status: int, target_status: int, operator_id: int | None = None,
    ) -> DataFactoryTemplate:
        # 普通编辑不访问业务库；造数规则变化使当前模板和上游入口失去执行资格。
        if before is None or before != cls.configuration_snapshot(template):
            cls.mark_configuration_pending(template)
        if target_status != previous_status:
            return cls.set_status(template.id, target_status, update_user_id=operator_id)
        return template

    @classmethod
    def validate_activation(
            cls,
            template: DataFactoryTemplate,
            test_env=None,
            allow_disabled_template_ids: set[int] | None = None,
    ) -> dict:
        from src.apps.data_factory.services.execution.runner import DataFactoryRunner

        DataFactoryRunner.require_template_entities_available(
            template,
            allow_disabled_template_ids=allow_disabled_template_ids or {template.id},
        )
        checked_environments = []
        failures = []
        for environment in cls.activation_environments(template, test_env):
            try:
                result = DataFactoryPreviewService.preview_template(
                    template_id=template.id,
                    overrides=template.field_overrides or {},
                    output_config=template.output_config,
                    test_env=environment,
                    activation_validation=True,
                )
                if not result.get("configuration_valid", result.get("can_debug_run")):
                    invalid_update = next(
                        (
                            item for item in result.get("post_insert_updates") or []
                            if not item.get("valid", False)
                        ),
                        None,
                    )
                    if invalid_update:
                        failures.append(
                            f"环境 {environment}：插入后回写配置无效：{invalid_update.get('message') or '请检查节点与字段配置'}"
                        )
                        continue
                    missing = result.get("all_missing_fields") or DataFactoryRunner.collect_preview_missing_fields(
                        result.get("template") or {},
                        result.get("entity") or {},
                        result.get("missing_fields") or [],
                        result.get("dependencies") or [],
                    )
                    fields = "、".join(
                        f"{item.get('path') or item.get('template_name') or template.name} / "
                        f"{item.get('field') or '未知字段'}"
                        for item in missing[:5]
                    )
                    failures.append(f"环境 {environment}：缺少有效字段值 {fields or '或配置不完整'}")
                else:
                    checked_environments.append(environment)
            except Exception as error:
                failures.append(f"环境 {environment}：{error}")
        if failures:
            if template.config_status != DataFactoryTemplateConfigStatusEnum.INCOMPLETE.value:
                template.config_status = DataFactoryTemplateConfigStatusEnum.INCOMPLETE.value
                template.save(update_fields=["config_status", "update_time"])
            raise DataFactoryError(DATA_FACTORY_SCENARIO_TEMPLATE_NOT_ALLOWED, value=(template.name, failures[0]))
        if template.config_status != DataFactoryTemplateConfigStatusEnum.READY.value:
            template.config_status = DataFactoryTemplateConfigStatusEnum.READY.value
            template.save(update_fields=["config_status", "update_time"])
        return {"template_id": template.id, "checked_environments": checked_environments}

    @classmethod
    def restore_invalidated_templates(cls, entity_id: int) -> dict:
        disable_log = DataFactoryEntityStatusLog.objects.filter(
            entity_id=entity_id,
            to_status=StatusEnum.FAIL.value,
        ).exclude(context={}).order_by("-id").first()
        context = disable_log.context if disable_log else {}
        records = context.get("invalidated_templates") or []
        previous_status_by_id = {
            int(item["id"]): item.get("status", StatusEnum.FAIL.value)
            for item in records
            if isinstance(item, dict) and item.get("id") is not None
        }
        template_ids = context.get("invalidated_template_ids") or list(previous_status_by_id)
        restored_template_ids = []
        failed_templates = []
        templates = DataFactoryTemplate.objects.select_related(
            "entity", "entity__datasource_alias",
        ).filter(id__in=template_ids).order_by("id")
        invalidated_id_set = {template.id for template in templates}
        for template in templates:
            # 新巡检记录只恢复原本启用的模板；旧记录未改模板 status，保持兼容。
            should_enable = (
                previous_status_by_id.get(template.id) == StatusEnum.SUCCESS.value
                if records
                else template.status == StatusEnum.SUCCESS.value
            )
            if not should_enable:
                continue
            try:
                cls.validate_activation(
                    template,
                    allow_disabled_template_ids=invalidated_id_set,
                )
                if template.status != StatusEnum.SUCCESS.value:
                    template.status = StatusEnum.SUCCESS.value
                    template.save(update_fields=["status", "update_time"])
                restored_template_ids.append(template.id)
            except Exception as error:
                failed_templates.append({"template_id": template.id, "reason": str(error)})
        return {
            "restored_template_ids": restored_template_ids,
            "failed_templates": failed_templates,
        }

    @staticmethod
    def set_status(
            template_id: int,
            status: int,
            update_user_id: int | None = None,
            test_env=None,
    ) -> DataFactoryTemplate:
        template = DataFactoryTemplate.objects.select_related(
            "entity", "entity__datasource_alias",
        ).get(id=template_id)
        if status == StatusEnum.SUCCESS.value:
            DataFactoryTemplateService.validate_activation(template, test_env)
        template.status = status
        if update_user_id is not None:
            template.update_user_id = update_user_id
        template.save(update_fields=["status", "update_user", "update_time"])
        return template
