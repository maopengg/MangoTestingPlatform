from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from src.apps.task_center.api.views.workbench_todo import WorkbenchTodoViews
from src.apps.task_center.services.workbench.todo import WorkbenchTodoService
from src.apps.user.services.authorization.endpoint_catalog import (
    endpoint_catalog, grouped_endpoint_catalog, http_endpoint_id, mcp_endpoint_id,
)
from src.apps.user.services.authorization.endpoint_permission import EndpointPermissionService
from src.apps.user.services.authorization.permission import PermissionMenuService
from src.interfaces.mcp.authentication import MangoAuthorizationMiddleware, component_policy, permission_error


class WorkbenchDefaultPermissionTests(SimpleTestCase):
    def setUp(self):
        self.user = SimpleNamespace(id=7, role_id=8, role=SimpleNamespace(name='游客'))
        self.todo = SimpleNamespace(id=11)
        self.visible = self.mock(WorkbenchTodoService, 'visible_queryset')
        self.visible.return_value.filter.return_value.first.return_value = self.todo
        self.can_handle = self.mock(WorkbenchTodoService, 'can_mark_handled', return_value=True)
        self.handle = self.mock(WorkbenchTodoService, 'mark_handled', return_value=True)
        self.mock(WorkbenchTodoService, 'serialize', return_value={'id': 11})
        self.mock(PermissionMenuService, 'is_effective_super_admin', return_value=False)
        self.mock(PermissionMenuService, 'permission_keys_for_user', return_value=set())
        self.mock(EndpointPermissionService, 'for_user',
                  side_effect=AssertionError('Fixed workbench actions must not read role grants'))

    def mock(self, owner, name, **kwargs):
        mocked = patch.object(owner, name, **kwargs)
        self.addCleanup(mocked.stop)
        return mocked.start()

    def request(self, user):
        request = APIRequestFactory().post('/api/system/index/todos/handled',
            {'id': 11, 'handle_note': '已核对处理结果'}, format='json')
        if user is not None:
            force_authenticate(request, user=SimpleNamespace(user_obj=user))
        return WorkbenchTodoViews.as_view({'post': 'mark_handled'})(request)

    def test_guest_and_ordinary_role_can_handle_visible_todo_without_grants(self):
        for role_name in ('游客', '普通角色'):
            with self.subTest(role=role_name):
                self.user.role.name = role_name
                response = self.request(self.user)
                self.assertEqual(response.data['code'], 200)
                self.visible.assert_called_with(self.user)
                self.visible.return_value.filter.assert_called_with(id=11)
                self.handle.assert_called_with(self.todo, self.user, '已核对处理结果')

    def test_anonymous_cannot_handle_todo(self):
        response = self.request(None)
        self.assertTrue(response.status_code in (401, 403) or response.data.get('code') != 200)
        self.visible.assert_not_called()
        self.handle.assert_not_called()

    def test_invisible_todo_is_not_handled(self):
        self.visible.return_value.filter.return_value.first.return_value = None
        response = self.request(self.user)
        self.assertNotEqual(response.data['code'], 200)
        self.can_handle.assert_not_called()
        self.handle.assert_not_called()

    def test_non_manual_todo_is_not_handled(self):
        self.can_handle.return_value = False
        response = self.request(self.user)
        self.assertNotEqual(response.data['code'], 200)
        self.handle.assert_not_called()

    def test_state_change_is_still_rejected(self):
        self.handle.return_value = False
        response = self.request(self.user)
        self.assertNotEqual(response.data['code'], 200)

    def test_mcp_actions_allow_guest_and_ordinary_role_but_remain_login_only(self):
        for role_name in ('游客', '普通角色'):
            self.user.role.name = role_name
            for tool in ('refresh_workbench_todos', 'update_workbench_todo_handled'):
                with self.subTest(role=role_name, tool=tool):
                    policy = component_policy(tool)
                    self.assertFalse(policy.public)
                    self.assertEqual(policy.permission_key, 'index.home:read')
                    self.assertIsNone(permission_error(self.user, tool, {}))
                    self.assertFalse(MangoAuthorizationMiddleware._visible(None, tool))

    def test_catalog_has_enabled_fixed_switches_under_home(self):
        ids = {
            http_endpoint_id('src.apps.task_center.api.views.workbench_todo.WorkbenchTodoViews',
                             'mark_handled', 'post'),
            mcp_endpoint_id('refresh_workbench_todos'), mcp_endpoint_id('update_workbench_todo_handled'),
        }
        rows = {row['id']: row for row in endpoint_catalog()}
        home = next(group for group in grouped_endpoint_catalog() if group['menu_key'] == 'index.home')
        for endpoint_id in ids:
            with self.subTest(endpoint=endpoint_id):
                self.assertTrue(rows[endpoint_id]['fixed'])
                self.assertTrue(rows[endpoint_id]['fixed_enabled'])
                self.assertIn(endpoint_id, {row['id'] for row in home['endpoints']})
