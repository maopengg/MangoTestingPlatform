from copy import deepcopy
import ast
import json
from pathlib import Path

from django.apps import apps
from django.db.migrations.loader import MigrationLoader
from django.test import SimpleTestCase
from django.urls import Resolver404, resolve
from mangotools.contracts import UiCaseExecutionContract, UiCaseResultContract

from src.apps.auto_api.schemas.case_version import ApiCaseVersionSelection
from pydantic import ValidationError
from src.apps.user.services.authorization.permission import PermissionMenuService


class GrayRetirementTests(SimpleTestCase):
    def test_legacy_repair_script_and_active_model_inventory_are_retired(self):
        server = Path(__file__).resolve().parents[4]
        self.assertFalse((server / 'version_migration_scripts/v_7_1_1_2026_08_06_datasource_hierarchy_repair.py').exists())
        # Validate the installed models and callers directly; the public
        # repository does not ship the separately maintained design inventory.
        retired_fields = {'gray_configs', 'gray_config_ids', 'gray_execution_log_ids'}
        for model in apps.get_models():
            self.assertNotEqual(model._meta.app_label, 'gray_config')
            self.assertFalse(retired_fields.intersection(field.name for field in model._meta.get_fields()))
        for path in (server / 'src').rglob('*.py'):
            if {'tests', 'migrations', '__pycache__'}.intersection(path.parts):
                continue
            for node in ast.walk(ast.parse(path.read_text())):
                names = [node.module] if isinstance(node, ast.ImportFrom) else (
                    [alias.name for alias in node.names] if isinstance(node, ast.Import) else []
                )
                self.assertFalse(any(name and name.startswith('src.apps.gray_config') for name in names), str(path))

    def test_removed_app_route_and_permissions_are_not_registered(self):
        self.assertFalse(apps.is_installed('src.apps.gray_config'))
        with self.assertRaises(Resolver404):
            resolve('/api/gray/repository')
        self.assertFalse(any(key == 'gray' or key.startswith('gray.')
                             for key in PermissionMenuService.all_permission_keys()))

    def test_fresh_migration_graph_has_no_missing_gray_nodes_or_models(self):
        loader = MigrationLoader(None)
        loader.graph.validate_consistency()
        state = loader.project_state()
        self.assertFalse(any(label == 'gray_config' for label, _ in state.models))
        self.assertIn(('test_center', 'projectproduct'), state.models)
        self.assertIn(('auto_data_factory', 'database'), state.models)

    def test_relational_case_versions_have_no_retired_gray_configuration(self):
        from src.apps.auto_api.models import ApiCaseRelease, ApiCaseDetailedParameter
        for model in (ApiCaseRelease, ApiCaseDetailedParameter):
            self.assertNotIn('gray_configs', {field.name for field in model._meta.concrete_fields})

    def test_old_gray_snapshot_is_not_accepted_as_an_execution_selection(self):
        source = {'case_id': 1, 'release_id': 2, 'execution_source': 'editing',
                  'runtime': {'gray_configs': [{'id': 7}]}}
        original = deepcopy(source)
        with self.assertRaises(ValidationError):
            ApiCaseVersionSelection.model_validate(source)
        self.assertEqual(source, original)

    def test_shared_ui_protocol_no_longer_defines_gray_fields(self):
        for contract in (UiCaseExecutionContract, UiCaseResultContract):
            self.assertNotIn('gray_config_ids', contract.model_fields)
            self.assertNotIn('gray_execution_log_ids', contract.model_fields)
