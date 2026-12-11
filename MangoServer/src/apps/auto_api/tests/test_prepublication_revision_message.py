from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from src.apps.auto_api.enums import ApiCaseReleaseStatusEnum as Status
from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.exceptions.definitions import API_CASE_PREPUBLICATION_APPROVAL_FORBIDDEN
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService as Service


class PrepublicationRevisionMessageTests(SimpleTestCase):
    def test_candidate_blocks_draft_changes(self):
        with patch.object(Service, 'single', return_value=Mock()):
            with self.assertRaises(AutoApiError):
                Service.editable(1)

    def test_revert_preserves_frozen_candidate_and_its_identity(self):
        candidate = Mock(id=101, api_case_id=1, status=Status.PREPUBLISHED.value)
        with patch.object(Service, 'lock_case', return_value=SimpleNamespace(project_product_id=9)), \
                patch.object(Service, 'single', return_value=candidate), \
                patch.object(Service, 'verify_product_owner') as owner, \
                patch.object(Service, 'touch') as touch, \
                patch.object(Service, 'sync_publication_todos') as sync:
            result = Service.revert_prepublication.__wrapped__(Service, 1, operator_id=7)
        self.assertIs(result, candidate)
        self.assertEqual(result.id, 101)
        self.assertEqual(result.status, Status.FROZEN.value)
        candidate.save.assert_called_once_with(update_fields=['status'])
        candidate.delete.assert_not_called()
        owner.assert_not_called()
        touch.assert_called_once()
        sync.assert_called_once_with(9)

    def test_approval_rejects_non_owner_before_reading_candidate(self):
        with patch.object(Service, 'lock_case'), \
                patch.object(Service, 'verify_product_owner',
                    side_effect=AutoApiError(API_CASE_PREPUBLICATION_APPROVAL_FORBIDDEN)), \
                patch.object(Service, 'single') as candidate:
            with self.assertRaises(AutoApiError):
                Service.approve_prepublication.__wrapped__(Service, 1, operator_id=7)
        candidate.assert_not_called()

    def test_release_selection_does_not_accept_retired_version(self):
        from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
        retired = SimpleNamespace(id=101, api_case_id=1, status=Status.RETIRED.value)
        with patch.object(ApiCaseVersionSelector, 'versions') as versions:
            versions.return_value.filter.return_value.first.return_value = retired
            for source in ('editing', 'prepublished', 'published'):
                with self.subTest(source=source), self.assertRaises(AutoApiError):
                    Service.resolve_release(1, 101, source=source)

    def test_mcp_publication_requires_release_and_optimistic_token(self):
        from src.apps.user.services.authorization.mcp_permission_registry import MCP_PERMISSION_RULES
        from src.interfaces.mcp.tools.api.case_tools.revision import register_case_revision_tools
        tools = {}

        class Registry:
            def tool(self, *args, **kwargs):
                def register(function):
                    tools[function.__name__] = function
                    return function
                return register

        register_case_revision_tools(Registry())
        import inspect
        signature = inspect.signature(tools['update_api_case_publication_status'])
        self.assertIn('release_id', signature.parameters)
        self.assertNotIn('revision_id', signature.parameters)
        self.assertIs(signature.parameters['expected_update_time'].default, inspect.Parameter.empty)
        self.assertEqual(MCP_PERMISSION_RULES['update_api_case_publication_status']['permission_key'],
                         'api.case:change')
