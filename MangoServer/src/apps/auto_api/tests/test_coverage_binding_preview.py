from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from src.apps.auto_api.enums.module_coverage import ModuleCoverageApiInfoBindingStatus as BindingStatus
from src.apps.auto_api.exceptions import AutoApiError, QUALITY_COVERAGE_INVALID
from src.apps.auto_api.services.coverage.module_coverage import ModuleCoverageService as Service


class CoverageBindingPreviewTests(SimpleTestCase):
    def setUp(self):
        self.current = SimpleNamespace(
            id=1, module_interface_id=2, module_id=3, source_key='example',
            interface_name='Example', method='GET', url='/example', mermaid='',
            node_ids=[], branch_ids=[], gap_reason='', next_action='', resumption_point='',
            scan=SimpleNamespace(), api_info_id=None,
            api_info_binding_status=BindingStatus.UNBOUND,
        )
        patcher = patch.object(Service, 'resolve_current_interface_snapshot', return_value=self.current)
        patcher.start()
        self.addCleanup(patcher.stop)
        definitions = patch.object(Service, 'resolve_uploaded_interface_definition',
                                   side_effect=lambda scan, payload: {**payload, 'method': 'GET', 'url': '/example'})
        definitions.start()
        self.addCleanup(definitions.stop)

    def test_no_target_and_non_bound_results_are_rejected(self):
        for status in (BindingStatus.UNBOUND, BindingStatus.MISMATCH, BindingStatus.AMBIGUOUS):
            for target in (None, SimpleNamespace(id=10, module_id=3)):
                with self.subTest(status=status, target=target), patch.object(
                        Service, 'resolve_api_info_binding', return_value=(target, status, '绑定不匹配')):
                    with self.assertRaises(AutoApiError) as caught:
                        Service.preview_interface_binding_correction(1, 10)
                    self.assertIn('绑定不匹配', caught.exception.msg)

    def test_valid_new_binding_without_interface_revision_remains_read_only(self):
        with patch.object(Service, 'resolve_api_info_binding', return_value=(
                SimpleNamespace(id=10, module_id=3), BindingStatus.BOUND, '')):
            result = Service.preview_interface_binding_correction(1, 10)
        self.assertEqual(result['target_binding']['api_info_id'], 10)
        self.assertNotIn('api_info_revision_id', result['target_binding'])
        self.assertTrue(result['changed'])
        self.assertTrue(result['will_create_incremental_snapshot'])
        self.assertFalse(result['history_snapshot_mutated'])
        self.assertFalse(result['api_info_owner_mutated'])

    def test_same_asset_binding_is_idempotent(self):
        self.current.api_info_id = 10
        self.current.api_info = SimpleNamespace(module_id=3)
        self.current.api_info_binding_status = BindingStatus.BOUND
        with patch.object(Service, 'resolve_api_info_binding', return_value=(
                SimpleNamespace(id=10, module_id=3), BindingStatus.BOUND, '')):
            result = Service.preview_interface_binding_correction(1, 10)
        self.assertFalse(result['changed'])
        self.assertFalse(result['will_create_incremental_snapshot'])
