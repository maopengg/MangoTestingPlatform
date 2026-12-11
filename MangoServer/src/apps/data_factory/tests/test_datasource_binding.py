import unittest
from types import SimpleNamespace
from unittest.mock import patch

from django.db import connections
from django.db.backends.sqlite3.base import DatabaseWrapper
from django.http import QueryDict
from django.test import SimpleTestCase, override_settings
from django.utils import timezone

from src.apps.data_factory.api.views.datasource_binding import DataFactoryDatasourceBindingCRUD
from src.apps.data_factory.enums import (
    DataFactoryCleanupStatusEnum, DataFactoryCleanupStrategyEnum, DataFactoryExecutionStatusEnum,
)
from src.apps.data_factory.exceptions import (
    DATA_SOURCE_BINDING_CLEANUP_REQUIRED, DATA_SOURCE_BINDING_EXECUTION_ACTIVE,
    DATA_SOURCE_DATABASE_CONFIG_DELETE_BINDING_INVALID, DataFactoryError,
)
from src.apps.data_factory.models import (
    Database, DataFactoryDatasourceAlias, DataFactoryDatasourceBinding, DataFactoryEntity,
    DataFactoryExecution, DataFactoryExecutionItem, DataFactoryTemplate, SqlExecutionRecord,
)
from src.apps.data_factory.services.datasource.datasource import DataFactoryDatasourceResolver
from src.apps.system.enums.executor import ExecutorTaskStatusEnum, ExecutorTaskTypeEnum
from src.apps.task_center.models import ExecutorTask, SocketConnection
from src.apps.test_center.models import ProductModule, Project, ProjectProduct, TestObject
from src.apps.user.models import Role, User
from src.common.responses.response_msg import RESPONSE_MSG_0210


class DataFactoryDatasourceBindingCRUDTests(SimpleTestCase):
    def setUp(self):
        aliases = patch(
            'src.apps.system.services.configuration.system_config.SystemConfigService.get_environment_display_names',
            return_value={},
        )
        aliases.start()
        self.addCleanup(aliases.stop)

    @patch.object(DataFactoryDatasourceBindingCRUD, 'get_existing_binding')
    def test_post_rejects_duplicate_alias_environment_binding(self, get_existing_binding):
        get_existing_binding.return_value = SimpleNamespace(id=7)
        request = SimpleNamespace(
            data={'datasource_alias': 1, 'environment': 0, 'data_source': 9},
            user={'id': 1},
        )

        response = DataFactoryDatasourceBindingCRUD().post(request)

        self.assertEqual(response.data['code'], 300)
        self.assertEqual(
            response.data['msg'],
            '当前逻辑数据库已绑定测试环境，请编辑现有绑定或先解绑',
        )

    @patch.object(DataFactoryDatasourceBindingCRUD, 'get_existing_binding')
    def test_internal_create_rejects_duplicate_instead_of_updating(self, get_existing_binding):
        get_existing_binding.return_value = SimpleNamespace(id=7)

        with self.assertRaises(DataFactoryError) as error:
            DataFactoryDatasourceBindingCRUD.inside_post({
                'datasource_alias': 1,
                'environment': 3,
                'data_source': 9,
            })

        self.assertIn('已绑定开发环境', error.exception.msg)

    def test_environment_name_has_readable_fallback(self):
        self.assertEqual(DataFactoryDatasourceBindingCRUD.environment_name(99), '环境99')
        self.assertEqual(DataFactoryDatasourceBindingCRUD.environment_name(None), '当前测试环境')


class DataFactoryDatasourceBindingDeletionTests(unittest.TestCase):
    def setUp(self):
        database = DatabaseWrapper({
            'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:', 'OPTIONS': {},
            'TIME_ZONE': None, 'CONN_MAX_AGE': 0, 'CONN_HEALTH_CHECKS': False,
            'AUTOCOMMIT': True, 'ATOMIC_REQUESTS': False,
        }, alias='default')
        self.addCleanup(connections.__setitem__, 'default', connections['default'])
        self.addCleanup(database.close)
        connections['default'] = database
        isolated = override_settings(
            DATABASE_ROUTERS=[],
            CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}},
        )
        isolated.enable()
        self.addCleanup(isolated.disable)
        with database.schema_editor() as editor:
            for model in (Role, User, Project, ProjectProduct, ProductModule, Database, DataFactoryDatasourceAlias,
                          DataFactoryDatasourceBinding, DataFactoryEntity, DataFactoryTemplate, DataFactoryExecution,
                          DataFactoryExecutionItem, SqlExecutionRecord, SocketConnection, ExecutorTask):
                editor.create_model(model)
        project = Project.objects.create(name='测试项目')
        self.product = ProjectProduct.objects.create(project=project, name='测试产品')
        self.alias = DataFactoryDatasourceAlias.objects.create(project_product=self.product, name='测试逻辑源')
        self.database = Database.objects.create(display_name='测试连接')
        self.binding = self.create_binding(0)

    def create_binding(self, environment):
        return DataFactoryDatasourceBinding.objects.create(
            datasource_alias=self.alias, database=self.database, environment=environment,
        )

    def create_execution(self, *, status=DataFactoryExecutionStatusEnum.SUCCESS, context=None):
        return DataFactoryExecution.objects.create(
            project_product=self.product, execution_no='test-execution', status=status.value, context=context or {},
        )

    def create_detail(self, execution, binding, alias='example', status=DataFactoryCleanupStatusEnum.SUCCESS):
        return DataFactoryExecutionItem.objects.create(
            execution=execution, datasource_binding=binding, database=self.database, alias=alias,
            cleanup_status=status.value,
        )

    def delete(self, query_params=None, *, allowed=True):
        request = SimpleNamespace(query_params=QueryDict(query_params or f'id={self.binding.pk}'), user={'id': 1})
        view = DataFactoryDatasourceBindingCRUD()
        with patch.object(view, 'has_instance_data_scope_permission', return_value=allowed):
            return view.delete(request).data['code']

    def test_unbind_removes_a_completed_execution_and_keeps_database_configuration(self):
        execution = self.create_execution()
        detail = self.create_detail(execution, self.binding)

        self.assertEqual(self.delete(), 200)
        self.assertFalse(DataFactoryDatasourceBinding.objects.filter(pk=self.binding.pk).exists())
        self.assertFalse(DataFactoryExecutionItem.objects.filter(pk=detail.pk).exists())
        self.assertFalse(DataFactoryExecution.objects.filter(pk=execution.pk).exists())
        self.assertTrue(Database.objects.filter(pk=self.database.pk).exists())
        self.assertTrue(DataFactoryDatasourceAlias.objects.filter(pk=self.alias.pk).exists())

    def test_unbind_only_removes_matching_details_and_context_from_a_shared_execution(self):
        other = self.create_binding(1)
        execution = self.create_execution(context={'removed': {'id': 1}, 'kept': {'id': 2}})
        self.create_detail(execution, self.binding, alias='removed')
        retained = self.create_detail(execution, other, alias='kept', status=DataFactoryCleanupStatusEnum.PENDING_MANUAL)

        self.assertEqual(self.delete(), 200)
        execution.refresh_from_db()
        self.assertEqual(execution.context, {'kept': {'id': 2}})
        self.assertEqual(list(DataFactoryExecutionItem.objects.filter(execution=execution)), [retained])
        self.assertTrue(DataFactoryDatasourceBinding.objects.filter(pk=other.pk).exists())

    def test_unfinished_cleanup_blocks_the_whole_batch_unbind(self):
        other = self.create_binding(1)
        execution = self.create_execution()
        safe = self.create_detail(execution, self.binding)
        pending = self.create_detail(execution, other, status=DataFactoryCleanupStatusEnum.PENDING_MANUAL)
        query = f'id[]={self.binding.pk}&id[]={other.pk}'

        self.assertEqual(self.delete(query), DATA_SOURCE_BINDING_CLEANUP_REQUIRED.code)
        self.assertEqual(DataFactoryDatasourceBinding.objects.count(), 2)
        self.assertEqual(set(DataFactoryExecutionItem.objects.filter(execution=execution)), {safe, pending})

    def test_unbind_checks_scope_before_deleting_history(self):
        execution = self.create_execution()
        detail = self.create_detail(execution, self.binding)

        self.assertEqual(self.delete(allowed=False), RESPONSE_MSG_0210[0])
        self.assertTrue(DataFactoryExecutionItem.objects.filter(pk=detail.pk).exists())

    def test_unbind_without_history_still_deletes_the_binding(self):
        self.assertEqual(self.delete(), 200)
        self.assertFalse(DataFactoryDatasourceBinding.objects.filter(pk=self.binding.pk).exists())

    def test_unbind_preserves_a_running_execution(self):
        execution = self.create_execution(status=DataFactoryExecutionStatusEnum.PROCEED)
        detail = self.create_detail(execution, self.binding)

        self.assertEqual(self.delete(), DATA_SOURCE_BINDING_EXECUTION_ACTIVE.code)
        self.assertTrue(DataFactoryExecutionItem.objects.filter(pk=detail.pk).exists())

    def test_queued_cleanup_keeps_even_a_cleaned_execution(self):
        execution = self.create_execution()
        detail = self.create_detail(execution, self.binding)
        ExecutorTask.objects.create(
            task_type=ExecutorTaskTypeEnum.DATA_FACTORY_CLEANUP.value,
            status=ExecutorTaskStatusEnum.PENDING.value, business_id=execution.pk, expired_at=timezone.now(),
        )

        self.assertEqual(self.delete(), DATA_SOURCE_BINDING_EXECUTION_ACTIVE.code)
        self.assertTrue(DataFactoryExecutionItem.objects.filter(pk=detail.pk).exists())

    def test_explicit_no_cleanup_policy_can_unbind(self):
        execution = self.create_execution()
        detail = self.create_detail(execution, self.binding, status=DataFactoryCleanupStatusEnum.SKIPPED)
        detail.cleanup_strategy = DataFactoryCleanupStrategyEnum.NONE.value
        detail.save(update_fields=['cleanup_strategy'])

        self.assertEqual(self.delete(), 200)
        self.assertFalse(DataFactoryExecution.objects.filter(pk=execution.pk).exists())

    def test_global_connection_requires_manual_unbind_first(self):
        with self.assertRaises(DataFactoryError) as error:
            self.database.delete()
        self.assertEqual(error.exception.code, DATA_SOURCE_DATABASE_CONFIG_DELETE_BINDING_INVALID.code)
        self.assertTrue(DataFactoryDatasourceBinding.objects.filter(pk=self.binding.pk).exists())

    def test_global_connection_delete_removes_legacy_history_after_unbinding(self):
        self.binding.delete()
        execution = self.create_execution()
        detail = self.create_detail(execution, None)
        self.database.delete()
        self.assertFalse(DataFactoryExecutionItem.objects.filter(pk=detail.pk).exists())
        self.assertFalse(DataFactoryExecution.objects.filter(pk=execution.pk).exists())


class DataFactoryDatasourceRuntimeStatusTests(SimpleTestCase):

    @patch('src.apps.data_factory.services.datasource.datasource.TestObject.objects.get')
    def test_entity_binding_reports_missing_test_object_as_business_error(self, get_test_object):
        get_test_object.side_effect = TestObject.DoesNotExist
        entity = SimpleNamespace(datasource_alias_id=9, name='订单')

        with self.assertRaisesMessage(
                DataFactoryError,
                '测试对象不存在或已删除，请使用存在的测试对象id查询',
        ) as raised:
            DataFactoryDatasourceResolver.resolve_entity_binding(entity, 6104)

        self.assertEqual(raised.exception.error_code, 'TEST_OBJECT_NOT_FOUND')
        self.assertEqual(raised.exception.details, {'test_object_id': 6104})

    @staticmethod
    def binding(alias_status):
        return SimpleNamespace(
            datasource_alias=SimpleNamespace(status=alias_status),
            db_c_status=1,
            db_rud_status=1,
            environment=1,
            test_object_id=None,
        )

    def test_disabled_alias_is_rejected_at_runtime(self):
        with self.assertRaisesMessage(DataFactoryError, '当前逻辑数据源已停用，请启用后再执行'):
            DataFactoryDatasourceResolver.require_alias_enabled(self.binding(0))

    @patch('src.apps.data_factory.services.datasource.datasource.SqlPermissionGuard.check')
    def test_enabled_alias_continues_to_permission_check(self, permission_check):
        binding = self.binding(1)

        DataFactoryDatasourceResolver.require_binding_permission(binding, write=False)

        permission_check.assert_called_once_with(
            'SELECT 1',
            allow_query=True,
            allow_write=True,
        )

    @patch.object(DataFactoryDatasourceResolver, 'require_alias_enabled')
    @patch('src.apps.data_factory.services.datasource.datasource.DataFactoryDatasourceBinding.objects.select_related')
    def test_binding_resolution_checks_alias_status(self, select_related, require_alias_enabled):
        binding = SimpleNamespace(
            database=SimpleNamespace(source_category=1, db_type=0),
            datasource_alias=SimpleNamespace(source_category=1, db_type=0),
        )
        queryset = select_related.return_value.filter.return_value
        queryset.order_by.return_value.first.return_value = binding

        result = DataFactoryDatasourceResolver.resolve_binding_by_env(9, 22, 1)

        self.assertIs(result, binding)
        require_alias_enabled.assert_called_once_with(binding)

    def test_sql_public_alias_accepts_enabled_relational_datasource(self):
        alias = SimpleNamespace(
            project_product_id=22,
            status=1,
            db_type=0,
        )

        DataFactoryDatasourceResolver.require_sql_public_alias(alias, 22)

    def test_sql_public_alias_rejects_redis(self):
        alias = SimpleNamespace(
            project_product_id=22,
            status=1,
            db_type=10,
        )

        with self.assertRaisesMessage(DataFactoryError, '仅支持MySQL、PostgreSQL和SQLite'):
            DataFactoryDatasourceResolver.require_sql_public_alias(alias, 22)

    def test_sql_public_alias_rejects_other_product(self):
        alias = SimpleNamespace(
            project_product_id=23,
            status=1,
            db_type=0,
        )

        with self.assertRaisesMessage(DataFactoryError, '不属于当前项目产品'):
            DataFactoryDatasourceResolver.require_sql_public_alias(alias, 22)
