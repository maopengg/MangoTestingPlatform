import unittest
from types import SimpleNamespace
from unittest.mock import patch

from django.db import IntegrityError, connections
from django.db.backends.sqlite3.base import DatabaseWrapper
from django.test import SimpleTestCase, override_settings

from src.apps.test_center.models import Project, ProjectProduct
from src.apps.user.api.views.department import DepartmentViews
from src.apps.user.models import Department, DepartmentProjectProductPermission, Role, User
from src.apps.user.services.authorization.department_scope import DepartmentProductScopeService
from src.common.responses.response_msg import RESPONSE_MSG_0209


class DepartmentProductScopeViewTests(SimpleTestCase):
    def test_view_delegates_to_the_authorization_service(self):
        request = SimpleNamespace(data={'department_id': 1, 'project_product_ids': [2, 3]}, user={'id': 4})
        with patch.object(DepartmentProductScopeService, 'replace') as replace:
            response = DepartmentViews().put_product_scope(request)
        replace.assert_called_once_with(department_id=1, project_product_ids=[2, 3], update_user_id=4)
        self.assertEqual(response.data['code'], RESPONSE_MSG_0209[0])


class DepartmentProductScopeTransactionTests(unittest.TestCase):
    alias = 'department_scope_test'

    def setUp(self):
        # 只创建内存测试夹具，不连接环境数据库、不执行迁移。
        database = DatabaseWrapper({
            'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:', 'OPTIONS': {},
            'TIME_ZONE': None, 'CONN_MAX_AGE': 0, 'CONN_HEALTH_CHECKS': False,
            'AUTOCOMMIT': True, 'ATOMIC_REQUESTS': False,
        }, alias=self.alias)
        connections[self.alias] = database
        self.addCleanup(connections.__delitem__, self.alias)
        self.addCleanup(database.close)
        fixture_models = (Role, User, Department, Project, ProjectProduct, DepartmentProjectProductPermission)

        class FixtureRouter:
            def db_for_write(inner_self, model, **hints):
                return self.alias if model in fixture_models else None

            db_for_read = db_for_write

        routing = override_settings(DATABASE_ROUTERS=[FixtureRouter()])
        routing.enable()
        self.addCleanup(routing.disable)
        with database.schema_editor() as editor:
            for model in fixture_models:
                editor.create_model(model)

        self.operator = User.objects.create(name='管理员', username='operator@example.com')
        self.department = Department.objects.create(name='待更新部门')
        other_department = Department.objects.create(name='其他部门')
        project = Project.objects.create(name='测试项目')
        old_product = ProjectProduct.objects.create(project=project, name='旧授权产品')
        self.new_product = ProjectProduct.objects.create(project=project, name='新授权产品')
        rows = DepartmentProjectProductPermission.objects
        self.old = rows.create(department=self.department, project_product=old_product, update_user=self.operator)
        self.other = rows.create(department=other_department, project_product=old_product)

    def test_failed_bulk_insert_restores_old_grant(self):
        with self.assertRaises(IntegrityError):
            DepartmentProductScopeService.replace(
                department_id=self.department.pk,
                project_product_ids=[self.new_product.pk, self.new_product.pk],
            )

        self.assertEqual(list(DepartmentProjectProductPermission.objects.all()), [self.old, self.other])
        self.old.refresh_from_db()
        self.assertEqual(self.old.update_user_id, self.operator.pk)

    def test_success_replaces_only_target_department_and_empty_list_clears_it(self):
        DepartmentProductScopeService.replace(
            department_id=self.department.pk, project_product_ids=[self.new_product.pk],
            update_user_id=self.operator.pk,
        )
        rows = DepartmentProjectProductPermission.objects
        new = rows.get(department=self.department)
        self.assertEqual((new.project_product_id, new.update_user_id), (self.new_product.pk, self.operator.pk))
        DepartmentProductScopeService.replace(department_id=self.department.pk, project_product_ids=[])
        self.assertEqual(list(rows.all()), [self.other])
