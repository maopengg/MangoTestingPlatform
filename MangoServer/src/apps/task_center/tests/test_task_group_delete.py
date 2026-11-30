from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from src.apps.task_center.api.views.task_group import ScheduledTaskGroupViews
from src.apps.user.services.authorization.permission import PermissionMenuService
from src.apps.user.tests.permission_fixtures import install_legacy_endpoint_snapshot


class TaskGroupDeleteTests(SimpleTestCase):
    def setUp(self):
        install_legacy_endpoint_snapshot(self)
        self.view = ScheduledTaskGroupViews.as_view({'delete': 'delete'})
        self.grants = {'timing.tasks:remove'}
        for name, result in (('is_effective_super_admin', False), ('permission_keys_for_user', self.grants)):
            mocked = patch.object(PermissionMenuService, name, return_value=result)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.groups = self.mock('src.apps.task_center.api.views.task_group.ScheduledTaskGroup.objects')
        self.groups.filter.return_value.first.return_value = SimpleNamespace(id=7, project_product_id=2)
        self.scope = self.mock(
            'src.apps.task_center.api.views.task_group.ProjectProductScopeService.has_project_product',
            return_value=True,
        )
        self.delete = self.mock('src.apps.task_center.api.views.task_group.ScheduledTaskGroupService.delete')

    def mock(self, target, **kwargs):
        mocked = patch(target, **kwargs)
        self.addCleanup(mocked.stop)
        return mocked.start()

    def request(self, query='', body=None, authenticated=True):
        request = APIRequestFactory().delete('/api/system/tasks/groups' + query, body or {}, format='json')
        if authenticated:
            force_authenticate(request, user=SimpleNamespace(user_obj=SimpleNamespace(id=42)))
        return self.view(request)

    def assert_deleted(self, response):
        self.assertEqual(response.data['code'], 200)
        self.groups.filter.assert_called_once_with(id=7, archived=False)
        self.scope.assert_called_once()
        self.delete.assert_called_once_with(7)

    def test_url_id(self):
        self.assert_deleted(self.request('?id=7'))

    def test_body_id(self):
        self.assert_deleted(self.request(body={'id': 7}))

    def test_body_string_id(self):
        self.assert_deleted(self.request(body={'id': '7'}))

    def test_url_id_takes_precedence_over_body(self):
        self.assert_deleted(self.request('?id=7', {'id': 8}))

    def test_missing_or_invalid_id_never_deletes(self):
        for query, body in (('', {}), ('?id=invalid', {'id': 7}), ('?id=', {'id': 7}),
                            ('', {'id': 'invalid'})):
            with self.subTest(query=query, body=body):
                response = self.request(query, body)
                self.assertEqual(response.data['code'], 39018)
                self.groups.filter.assert_not_called()
                self.delete.assert_not_called()

    def test_url_and_body_cannot_bypass_endpoint_permission(self):
        self.grants.clear()
        for query, body in (('?id=7', {}), ('', {'id': 7})):
            with self.subTest(query=query):
                response = self.request(query, body)
                self.assertTrue(response.status_code in (401, 403) or response.data.get('code') != 200)
                self.groups.filter.assert_not_called()
                self.delete.assert_not_called()

    def test_anonymous_cannot_delete(self):
        response = self.request('?id=7', authenticated=False)
        self.assertTrue(response.status_code in (401, 403) or response.data.get('code') != 200)
        self.groups.filter.assert_not_called()
        self.delete.assert_not_called()

    def test_url_and_body_cannot_bypass_product_scope(self):
        self.scope.return_value = False
        for query, body in (('?id=7', {}), ('', {'id': 7})):
            with self.subTest(query=query):
                response = self.request(query, body)
                self.assertNotEqual(response.data['code'], 200)
                self.delete.assert_not_called()

    def test_missing_group_never_deletes(self):
        self.groups.filter.return_value.first.return_value = None
        response = self.request('?id=7')
        self.assertNotEqual(response.data['code'], 200)
        self.scope.assert_not_called()
        self.delete.assert_not_called()
