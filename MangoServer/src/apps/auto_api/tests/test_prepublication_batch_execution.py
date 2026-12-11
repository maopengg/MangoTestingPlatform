from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.exceptions.definitions import API_CASE_VERSION_STATE_CONFLICT
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService as Service


class PrepublicationBatchExecutionTests(SimpleTestCase):
    def batch(self, ids, mode='prepublished'):
        return Service.resolve_batch_executions.__wrapped__(
            Service, ids, execution_version=mode, operator_id=7)

    def test_accepts_only_explicit_execution_modes(self):
        for mode in ('editing', 'prepublished', 'published'):
            self.assertEqual(Service.normalize_batch_execution_version(mode), mode)
        with self.assertRaises(AutoApiError):
            self.batch([1], 'latest')

    def test_candidate_selection_keeps_exact_release_identity(self):
        candidate = SimpleNamespace(id=101, api_case_id=1, version_no=None)
        with patch.object(Service, 'lock_case'), patch.object(Service, 'single', return_value=candidate) as lookup:
            result = self.batch([1])[1]
        lookup.assert_called_once_with(1, 'prepublished')
        self.assertEqual(result.release_id, 101)
        self.assertEqual(result.execution_source, 'prepublished')
        candidate.id = 999
        self.assertEqual(result.release_id, 101)

    def test_editing_freezes_instead_of_using_publication(self):
        frozen = SimpleNamespace(id=102, api_case_id=1, version_no=None)
        with patch.object(Service, 'lock_case'), patch.object(Service, 'single') as lookup, \
                patch.object(Service, 'freeze', return_value=frozen) as freeze:
            result = self.batch([1], 'editing')[1]
        freeze.assert_called_once_with(1, operator_id=7)
        lookup.assert_not_called()
        self.assertEqual(result.release_id, 102)

    def test_batch_locks_in_stable_order_and_deduplicates(self):
        with patch.object(Service, 'lock_case') as lock, patch.object(Service, 'single') as lookup:
            lookup.side_effect = [SimpleNamespace(id=100 + pk, api_case_id=pk, version_no=1) for pk in (1, 2)]
            result = self.batch([2, 1, 2], 'published')
        self.assertEqual([call.args[0] for call in lock.call_args_list], [1, 2])
        self.assertEqual(list(result), [1, 2])

    def test_missing_candidate_does_not_fall_back_to_another_mode(self):
        with patch.object(Service, 'lock_case'), patch.object(Service, 'single',
                side_effect=AutoApiError(API_CASE_VERSION_STATE_CONFLICT)) as lookup, \
                patch.object(Service, 'freeze') as freeze:
            with self.assertRaises(AutoApiError):
                self.batch([1])
        lookup.assert_called_once_with(1, 'prepublished')
        freeze.assert_not_called()
