import unittest
from types import SimpleNamespace
from unittest.mock import patch

from django.db import connections
from django.db.backends.sqlite3.base import DatabaseWrapper
from django.http import QueryDict
from django.test import override_settings
from mangotools.enums import StatusEnum

from src.apps.data_factory.api.views.entity import DataFactoryEntityCRUD
from src.apps.data_factory.api.views.template import DataFactoryTemplateCRUD, DataFactoryTemplateViews
from src.apps.data_factory.enums import DataFactoryTemplateConfigStatusEnum
from src.apps.data_factory.exceptions import (
    DATA_FACTORY_CONFIG_INVALID,
    DATA_FACTORY_ENTITY_SCENARIO_TEMPLATE_RELATION_DELETE_BINDING_INVALID,
    DataFactoryError,
)
from src.apps.data_factory.models import (
    DataFactoryDatasourceAlias, DataFactoryEntity, DataFactoryEntityStatusLog, DataFactoryField,
    DataFactoryTemplate, DataFactoryTemplateItem,
)
from src.apps.data_factory.services.assets.template import DataFactoryTemplateService
from src.apps.data_factory.services.assets.template_mutation import DataFactoryTemplateMutationService
from src.apps.test_center.models import ProductModule, Project, ProjectProduct
from src.apps.user.models import Role, User
from src.common.responses.response_msg import RESPONSE_MSG_0002, RESPONSE_MSG_0005, RESPONSE_MSG_0082


class TemplateMutationTests(unittest.TestCase):
    def setUp(self):
        # 仅在内存中创建当前测试依赖的表，不连接部署数据库，不执行迁移。
        database = DatabaseWrapper({
            "ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:", "OPTIONS": {},
            "TIME_ZONE": None, "CONN_MAX_AGE": 0, "CONN_HEALTH_CHECKS": False,
            "AUTOCOMMIT": True, "ATOMIC_REQUESTS": False,
        }, alias="default")
        connection = connections["default"]
        connections["default"] = database
        self.addCleanup(connections.__setitem__, "default", connection)
        self.addCleanup(database.close)
        isolated = override_settings(
            DATABASE_ROUTERS=[],
            CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
        )
        isolated.enable()
        self.addCleanup(isolated.disable)
        with database.schema_editor() as editor:
            for model in (Role, User, Project, ProjectProduct, ProductModule, DataFactoryDatasourceAlias,
                          DataFactoryEntity, DataFactoryEntityStatusLog, DataFactoryField,
                          DataFactoryTemplate, DataFactoryTemplateItem):
                editor.create_model(model)

        self.operator = User.objects.create(name="测试操作人", username="operator@example.com")
        project = Project.objects.create(name="测试项目")
        self.product = ProjectProduct.objects.create(project=project, name="测试产品")
        self.module = ProductModule.objects.create(project_product=self.product, name="测试模块", level=3)
        self.entity = DataFactoryEntity.objects.create(project_product=self.product, module=self.module, name="测试实体")
        self.child = self.make_template("子模板")

    def make_template(self, name, **kwargs):
        kwargs.setdefault("status", StatusEnum.FAIL.value)
        return DataFactoryTemplate.objects.create(
            name=name, project_product=self.product, module=self.module, entity=self.entity, **kwargs,
        )

    def request(self, data):
        return SimpleNamespace(data=data, user={"id": self.operator.pk})

    def delete_entity(self, entity):
        request = SimpleNamespace(
            query_params=QueryDict(f"id={entity.pk}"),
            user={"id": self.operator.pk},
        )
        view = DataFactoryEntityCRUD()
        with patch.object(view, "has_instance_data_scope_permission", return_value=True):
            return view.delete(request)

    def test_entity_delete_rejects_a_template_reference(self):
        response = self.delete_entity(self.entity)
        expected = DATA_FACTORY_ENTITY_SCENARIO_TEMPLATE_RELATION_DELETE_BINDING_INVALID
        self.assertEqual(response.data["code"], expected.code, response.data)
        self.assertEqual(response.data["msg"], expected.message)
        self.assertTrue(DataFactoryEntity.objects.filter(pk=self.entity.pk).exists())
        self.assertTrue(DataFactoryTemplate.objects.filter(pk=self.child.pk).exists())

    def test_entity_delete_removes_an_unreferenced_entity(self):
        entity = DataFactoryEntity.objects.create(project_product=self.product, name="未关联实体")
        response = self.delete_entity(entity)
        self.assertEqual(response.data["code"], RESPONSE_MSG_0005[0], response.data)
        self.assertFalse(DataFactoryEntity.objects.filter(pk=entity.pk).exists())

    def test_http_and_service_use_same_save_rules_and_keep_response_shape(self):
        old = self.make_template("旧默认模板", is_default=True)
        response = DataFactoryTemplateCRUD().post(self.request({
            "name": "父模板", "project_product": self.product.pk, "module": self.module.pk,
            "entity": self.entity.pk, "status": StatusEnum.FAIL.value, "is_default": True,
            "items": [{"child_template": self.child.pk, "name": "引用子模板"}],
        }))
        self.assertEqual(response.data["code"], RESPONSE_MSG_0002[0], response.data)
        data = response.data["data"]
        self.assertEqual(data["items"][0]["child_template"], self.child.pk)
        self.assertEqual(data["update_user"], self.operator.pk)
        old.refresh_from_db()
        self.assertFalse(old.is_default)
        target = DataFactoryTemplate.objects.get(pk=data["id"])
        item = target.items.get()
        self.assertEqual(item.update_user_id, self.operator.pk)

        # 子项不传时保留，且只改元数据不触发启用校验。
        target.config_status = DataFactoryTemplateConfigStatusEnum.READY.value
        target.save(update_fields=["config_status"])
        with patch.object(DataFactoryTemplateService, "validate_activation") as activate:
            updated = DataFactoryTemplateCRUD().put(self.request({"id": target.pk, "description": "更新说明"}))
        self.assertEqual(updated.data["code"], RESPONSE_MSG_0082[0], updated.data)
        self.assertEqual(target.items.get().pk, item.pk)
        target.refresh_from_db()
        self.assertEqual(target.config_status, DataFactoryTemplateConfigStatusEnum.READY.value)
        activate.assert_not_called()

        updated = DataFactoryTemplateMutationService.update(target.pk, {"items": []})
        self.assertEqual(updated.config_status, DataFactoryTemplateConfigStatusEnum.INCOMPLETE.value)
        self.assertFalse(target.items.exists())

    def test_foreign_item_rejects_batch_and_rolls_back_parent_and_new_child(self):
        target = self.make_template("父模板")
        old = DataFactoryTemplateItem.objects.create(template=target, child_template=self.child, name="保留项")
        sibling = self.make_template("其他模板")
        foreign = DataFactoryTemplateItem.objects.create(template=sibling, child_template=self.child, name="其他项")
        with self.assertRaises(DataFactoryError) as rejected:
            DataFactoryTemplateMutationService.update(target.pk, {
                "description": "不得提交",
                "items": [{"child_template": self.child.pk}, {"id": foreign.pk, "child_template": self.child.pk}],
            })
        self.assertEqual(rejected.exception.code, DATA_FACTORY_CONFIG_INVALID.code)
        target.refresh_from_db()
        self.assertIsNone(target.description)
        self.assertEqual(list(target.items.all()), [old])
        self.assertEqual(list(sibling.items.all()), [foreign])

    def test_copy_and_sync_keep_items_and_invalidate_parent_readiness(self):
        overrides = {"value": {"generator_type": 1, "generator_config": {"value": 0}}}
        target = self.make_template("父模板", is_default=True, field_overrides=overrides)
        source_item = DataFactoryTemplateItem.objects.create(
            template=target, child_template=self.child, name="关联项", sort=3, field_overrides=overrides,
        )
        response = DataFactoryTemplateViews().copy(self.request({"id": target.pk}))
        self.assertEqual(response.data["code"], 200, response.data)
        copied = DataFactoryTemplate.objects.get(pk=response.data["data"]["id"])
        copied_item = copied.items.get()
        self.assertFalse(copied.is_default)
        self.assertEqual(copied.name, "父模板_副本")
        self.assertNotEqual(copied_item.pk, source_item.pk)
        self.assertEqual((copied_item.child_template_id, copied_item.sort), (self.child.pk, 3))
        self.assertEqual(copied_item.field_overrides, overrides)
        parent = self.make_template("上游模板", config_status=DataFactoryTemplateConfigStatusEnum.READY.value)
        DataFactoryTemplateItem.objects.create(template=parent, child_template=target, name="上游关联")

        result = DataFactoryTemplateViews().sync_fields(self.request({"id": target.pk}))
        self.assertEqual(result.data["code"], 200, result.data)
        target.refresh_from_db()
        parent.refresh_from_db()
        self.assertEqual(target.field_overrides, {})
        self.assertEqual(parent.config_status, DataFactoryTemplateConfigStatusEnum.INCOMPLETE.value)
        source_item.refresh_from_db()
        self.assertEqual((source_item.field_overrides, source_item.update_user_id), ({}, self.operator.pk))
        copied_item.refresh_from_db()
        self.assertEqual(copied_item.field_overrides, overrides)

    def test_copy_activation_failure_rolls_back_template_and_items(self):
        source = self.make_template("启用模板", status=StatusEnum.SUCCESS.value)
        DataFactoryTemplateItem.objects.create(template=source, child_template=self.child, name="子项")
        with patch.object(DataFactoryTemplateService, "validate_activation", side_effect=DataFactoryError(
                DATA_FACTORY_CONFIG_INVALID, value=("测试校验失败",),
        )):
            with self.assertRaises(DataFactoryError):
                DataFactoryTemplateMutationService.copy(source.pk, name="未完成的副本", test_env=0)
        self.assertFalse(DataFactoryTemplate.objects.filter(name="未完成的副本").exists())
        self.assertEqual(DataFactoryTemplateItem.objects.count(), 1)
