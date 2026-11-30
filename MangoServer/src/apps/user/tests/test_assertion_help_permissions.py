from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import resolve
from rest_framework.test import APIRequestFactory, force_authenticate

from src.apps.system.api.views.system_api import SystemViews
from src.apps.user.services.authorization.endpoint_catalog import (
    endpoint_catalog, grouped_endpoint_catalog, http_endpoint_id, mcp_endpoint_id,
)
from src.apps.user.services.authorization.endpoint_permission import EndpointPermissionService
from src.apps.user.services.authorization.permission import PermissionMenuService
from src.interfaces.mcp.authentication import component_policy, permission_error


class AssertionHelpPermissionTests(SimpleTestCase):
    MCP_METHOD_TOOLS = (
        'get_api_assertion_methods', 'get_api_assertion_schema',
        'get_ui_assertion_methods', 'get_ui_public_assertion_methods',
    )

    def setUp(self):
        self.endpoint_id = http_endpoint_id(
            'src.apps.system.api.views.system_api.SystemViews', 'assertion_test', 'post',
        )

    def request(self, user):
        request = APIRequestFactory().post('/api/system/assertion/test', {'assertions': []}, format='json')
        if user is not None:
            force_authenticate(request, user=SimpleNamespace(user_obj=user))
        return SystemViews.as_view({'post': 'assertion_test'})(request)

    def test_http_allows_logged_in_guest_and_ordinary_role_without_endpoint_grants(self):
        for role_name in ('游客', '普通角色'):
            user = SimpleNamespace(id=7, role_id=8, role=SimpleNamespace(name=role_name))
            with (
                self.subTest(role=role_name),
                patch.object(PermissionMenuService, 'is_effective_super_admin', return_value=False),
                patch.object(EndpointPermissionService, 'for_user',
                             side_effect=AssertionError('Fixed help must not read role endpoint grants')),
                patch.object(SystemViews, '_execute_assertion_test_groups', return_value={'status': True}) as run,
            ):
                response = self.request(user)
                self.assertEqual(response.data['code'], 200)
                run.assert_called_once_with([])

    def test_http_rejects_anonymous_before_running_assertions(self):
        with patch.object(SystemViews, '_execute_assertion_test_groups') as run:
            response = self.request(None)
        self.assertTrue(response.status_code in (401, 403) or response.data.get('code') != 200)
        run.assert_not_called()

    def test_catalog_exposes_fixed_enabled_switch_under_assertion_help(self):
        ids = {self.endpoint_id, *(mcp_endpoint_id(name) for name in self.MCP_METHOD_TOOLS)}
        rows = {row['id']: row for row in endpoint_catalog()}
        group = next(row for row in grouped_endpoint_catalog() if row['menu_key'] == 'help.assertion')
        grouped_ids = {row['id'] for row in group['endpoints']}
        for endpoint_id in ids:
            with self.subTest(endpoint=endpoint_id):
                self.assertTrue(rows[endpoint_id]['fixed'])
                self.assertTrue(rows[endpoint_id]['fixed_enabled'])
                self.assertIn(endpoint_id, grouped_ids)

    def test_mcp_method_queries_are_login_only_and_do_not_require_asset_scope(self):
        for role_name in ('游客', '普通角色'):
            user = SimpleNamespace(id=7, role_id=8, role=SimpleNamespace(name=role_name))
            with (
                patch.object(PermissionMenuService, 'is_effective_super_admin', return_value=False),
                patch.object(PermissionMenuService, 'permission_keys_for_user', return_value=set()),
                patch.object(EndpointPermissionService, 'for_user',
                             side_effect=AssertionError('Fixed help must not read role endpoint grants')),
                patch('src.interfaces.mcp.authentication.resolve_project_product_ids') as scope,
            ):
                for name in self.MCP_METHOD_TOOLS:
                    with self.subTest(role=role_name, tool=name):
                        policy = component_policy(name)
                        self.assertFalse(policy.public)
                        self.assertEqual(policy.permission_key, 'help.assertion:read')
                        self.assertIsNone(permission_error(user, name, {}))
                scope.assert_not_called()

    def test_executor_cancel_remains_configurable_and_default_denied(self):
        match = resolve('/api/system/executor/task/cancel')
        owner = f'{match.func.cls.__module__}.{match.func.cls.__name__}'
        ids = {http_endpoint_id(owner, match.func.actions['post'], 'post')}
        rows = {row['id']: row for row in endpoint_catalog()}
        for endpoint_id in ids:
            with self.subTest(endpoint=endpoint_id):
                self.assertFalse(rows[endpoint_id]['fixed'])
                self.assertFalse(EndpointPermissionService.decision({}, endpoint_id))

    def test_mcp_assertion_asset_mutations_are_not_granted(self):
        user = SimpleNamespace(id=7)
        with (
            patch.object(PermissionMenuService, 'is_effective_super_admin', return_value=False),
            patch.object(EndpointPermissionService, 'for_user', return_value={}),
        ):
            for name in ('update_api_case_scenario', 'generate_api_case_scenario_assertions'):
                with self.subTest(tool=name):
                    self.assertIsNotNone(component_policy(name))
                    self.assertIsNotNone(permission_error(user, name, {}))
