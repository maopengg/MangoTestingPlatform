import inspect
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from src.apps.auto_api.exceptions import API_VERSION_API_INFO_REVISION_NOT_FOUND, AutoApiError
from src.apps.auto_api.services.api_case.step import ApiCaseStepService as Service
from src.apps.auto_api.api.views.api_case_detailed import ApiCaseDetailedCRUD


class ApiCaseStepUpdateTests(SimpleTestCase):
    def setUp(self):
        self.step = SimpleNamespace(id=10, release_id=2, release=SimpleNamespace(api_case_id=1),
            api_info_id=20, api_info_release_id=30, execution_config={}, save=Mock())
        self.version = SimpleNamespace(steps=Mock())
        self.version.steps.get.return_value = self.step
        for name, value in (('get_step', self.step), ('validate_project', None)):
            guard = patch.object(Service, name, return_value=value)
            guard.start()
            self.addCleanup(guard.stop)

    def update(self, api_info_id=40, revision_id=50):
        return Service.update_step(10, api_info_id=api_info_id, api_info_release_id=revision_id,
            execution_config={'is_recovery': True}, operator_id=4, expected_update_time='token')

    @patch('src.apps.auto_api.services.api_case.step.ApiCaseAggregateMutationService.mutate')
    @patch.object(Service, 'resolve_api_runtime')
    def test_binding_and_recovery_update_use_draft_and_optimistic_token(self, resolve, mutate):
        resolve.return_value = (None, 50)
        mutate.side_effect = lambda case_id, **kw: kw['operation'](self.version)
        self.update()
        self.assertEqual((self.step.api_info_id, self.step.api_info_release_id), (40, 50))
        self.assertEqual(self.step.execution_config, {'is_recovery': True})
        self.assertEqual(mutate.call_args.kwargs['release_id'], 2)
        self.assertEqual(mutate.call_args.kwargs['expected_update_time'], 'token')
        self.step.save.assert_called_once_with(update_fields=['api_info', 'api_info_release', 'execution_config'])

    @patch('src.apps.auto_api.services.api_case.step.ApiCaseAggregateMutationService.mutate')
    @patch.object(Service, 'resolve_api_runtime', side_effect=AutoApiError(API_VERSION_API_INFO_REVISION_NOT_FOUND))
    def test_invalid_revision_never_partially_saves_binding_or_recovery(self, resolve, mutate):
        mutate.side_effect = lambda case_id, **kw: kw['operation'](self.version)
        with self.assertRaises(AutoApiError):
            self.update()
        self.step.save.assert_not_called()
        self.assertEqual((self.step.api_info_id, self.step.api_info_release_id), (20, 30))

    @patch('src.apps.auto_api.services.api_case.step.ApiCaseAggregateMutationService.mutate')
    @patch.object(Service, 'resolve_api_runtime')
    def test_unchanged_interface_keeps_pinned_revision_and_still_validates_it(self, resolve, mutate):
        resolve.return_value = (None, 30)
        mutate.side_effect = lambda case_id, **kw: kw['operation'](self.version)
        self.update(20, 30)
        resolve.assert_called_once_with(20, api_info_release_id=30)
        self.assertEqual(self.step.api_info_release_id, 30)


class ApiCaseStepUpdateScopeTests(SimpleTestCase):
    def test_http_checks_case_scope_and_new_interface_scope_before_mutation(self):
        case = SimpleNamespace(id=1)
        info = SimpleNamespace(id=40)
        revision = SimpleNamespace(id=50)
        step = SimpleNamespace(id=10, release_id=2, release=SimpleNamespace(api_case=case),
            api_info=info, api_info_release=revision, execution_config={})
        view = ApiCaseDetailedCRUD()
        request = SimpleNamespace(data={'id': 10, 'expected_update_time': 'token'})
        with patch.object(Service, 'get_step', return_value=step), \
                patch.object(view, 'serializer') as serializer, \
                patch.object(view, 'has_instance_data_scope_permission') as scope, \
                patch.object(view, 'get_operator_id', return_value=4), \
                patch('src.apps.auto_api.api.views.api_case_detailed.ApiCaseVersionSelector.identity', return_value={}), \
                patch.object(Service, 'update_step', return_value={'step_id': 10}) as update:
            serializer.return_value.validated_data = {'api_info': info, 'api_info_release': revision}
            for grants in ([False], [True, False]):
                scope.side_effect = grants
                inspect.unwrap(view.put)(view, request)
                update.assert_not_called()
            scope.side_effect = [True, True]
            inspect.unwrap(view.put)(view, request)
            update.assert_called_once_with(10, api_info_id=40, api_info_release_id=50,
                execution_config={}, expected_update_time='token', operator_id=4)
