from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.http import QueryDict
from django.test import SimpleTestCase

from src.apps.user.api.views.user import UserViews
from src.apps.user.selectors.personal_access import PersonalAccessSelector


class PersonalAccessTests(SimpleTestCase):
    def setUp(self):
        self.user = SimpleNamespace(id=7)
        target = 'src.apps.user.selectors.personal_access'
        self.scope = patch(f'{target}.ProjectProductScopeService').start()
        self.scope.can_view_all_project_data.return_value = False
        self.scope.project_product_ids_for_user.return_value = {3}
        self.menu = patch(f'{target}.PermissionMenuService').start()
        self.menu.is_effective_super_admin.return_value = False
        self.menu.menu_keys_for_user.return_value = {'ui.case', 'hidden.page'}
        self.menu.menu_tree.return_value = [{'menuName': 'UI', 'permissionKey': 'ui', 'children': [
            {'menuName': '用例', 'permissionKey': 'ui.case'}, {'menuName': '配置', 'permissionKey': 'ui.settings'},
            {'menuName': '隐藏详情', 'permissionKey': 'hidden.page', 'hidden': True}]}]
        self.products = MagicMock()
        self.products.filter.return_value = self.products
        self.products.order_by.return_value = self.products
        self.products.values.return_value = [{'id': 3, 'name': 'Product', 'project_id': 2, 'project__name': 'Project'}]
        patch(f'{target}.TestCenterQuerySelector').start().project_product.return_value = self.products
        self.addCleanup(patch.stopall)

    def test_tree_preserves_parents_and_excludes_ungranted_and_hidden_menus(self):
        result = PersonalAccessSelector.read(self.user)
        self.products.filter.assert_any_call(id__in={3})
        self.assertEqual(result['menu_tree'], [{'key': 'ui', 'title': 'UI', 'children': [{'key': 'ui.case', 'title': '用例'}]}])
        self.assertEqual(result['project_tree'], [{'key': 'project:2', 'title': 'Project', 'children': [{'key': 'product:3', 'title': 'Product'}]}])
        self.assertEqual(result['menu_count'], 1)
        self.assertNotIn('endpoints', result)
        self.assertNotIn('counts', result)

    def test_admin_and_guest_global_visibility_do_not_use_an_empty_scope_as_all(self):
        self.menu.is_effective_super_admin.return_value = True
        self.assertTrue(PersonalAccessSelector.read(self.user)['unrestricted_projects'])
        self.scope.project_product_ids_for_user.assert_not_called()
        self.menu.is_effective_super_admin.return_value = False
        self.scope.can_view_all_project_data.return_value = True
        self.assertTrue(PersonalAccessSelector.read(self.user)['unrestricted_projects'])
        self.scope.can_view_all_project_data.return_value = False
        self.scope.project_product_ids_for_user.return_value = set()
        self.assertFalse(PersonalAccessSelector.read(self.user)['unrestricted_projects'])
        self.products.filter.assert_any_call(id__in=set())

    def test_products_group_by_project_and_empty_results_are_explicit(self):
        self.products.values.return_value = [
            {'id': 3, 'name': 'One', 'project_id': 2, 'project__name': 'Project'},
            {'id': 4, 'name': 'Two', 'project_id': 2, 'project__name': 'Project'}]
        result = PersonalAccessSelector.read(self.user)
        self.assertEqual(len(result['project_tree']), 1)
        self.assertEqual(len(result['project_tree'][0]['children']), 2)
        self.products.values.return_value = []
        self.menu.menu_keys_for_user.return_value = set()
        result = PersonalAccessSelector.read(self.user)
        self.assertEqual(result['project_tree'], [])
        self.assertEqual(result['menu_tree'], [])

    def test_personal_endpoint_ignores_requested_user_and_role_ids(self):
        request = SimpleNamespace(user=SimpleNamespace(user_obj=self.user), query_params=QueryDict('id=99&role_id=88'))
        with patch.object(PersonalAccessSelector, 'read', return_value={}) as read:
            self.assertEqual(UserViews().get_current_access(request).data['code'], 200)
        read.assert_called_once_with(self.user)
