from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase
from pydantic import ValidationError

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.models import (
    ApiInfo, ApiInfoHttpConfig, ModuleCoverageCase, ModuleCoverageCaseSnapshot,
    ModuleCoverageInterfaceSnapshot, ModuleCoverageModuleInterface,
)
from src.apps.auto_api.api.serializers.module_coverage_case import ModuleCoverageCaseSerializer
from src.apps.auto_api.api.serializers.module_coverage_interface import ModuleCoverageInterfaceSnapshotSerializer
from src.apps.auto_api.selectors.querysets import ApiQuerySelector
from src.apps.auto_api.schemas.module_coverage import ModuleCoverageInterfacePayload, ModuleCoverageInterfaceUploadItem
from src.apps.auto_api.services.coverage.module_coverage import ModuleCoverageService


class CoverageApiInfoDefinitionTests(SimpleTestCase):
    @staticmethod
    def interface_snapshot():
        api = ApiInfo(id=1, name="记录查询", module_id=5, project_product_id=3, url="/records")
        api.http_config = ApiInfoHttpConfig(api_info=api, method=1, url="/records")
        return ModuleCoverageInterfaceSnapshot(id=4, api_info=api)

    def test_coverage_models_do_not_store_definitions_or_interface_revisions(self):
        for model in (ModuleCoverageCase, ModuleCoverageInterfaceSnapshot, ModuleCoverageModuleInterface):
            fields = {field.name for field in model._meta.concrete_fields}
            self.assertFalse(fields & {"interface_name", "method", "url", "api_info_revision"})

    def test_interface_definition_follows_api_info_without_a_revision(self):
        snapshot = self.interface_snapshot()
        self.assertEqual((snapshot.interface_name, snapshot.method, snapshot.url),
                         ("记录查询", "POST", "/records"))
        snapshot.api_info.name = "新的名称"
        snapshot.api_info.http_config.method = 0
        snapshot.api_info.http_config.url = "/editing-path"
        self.assertEqual((snapshot.interface_name, snapshot.method, snapshot.url),
                         ("新的名称", "GET", "/editing-path"))

    def test_case_uses_its_own_interface_identity(self):
        interface = self.interface_snapshot()
        snapshot = ModuleCoverageCaseSnapshot(id=6, interface_snapshot=interface)
        case = ModuleCoverageCase(id=7, current_snapshot=snapshot)
        self.assertEqual((case.interface_name, case.method, case.url),
                         ("记录查询", "POST", "/records"))

    def test_missing_identity_does_not_guess_a_definition(self):
        self.assertEqual(ModuleCoverageInterfaceSnapshot().request_definition, {})
        self.assertEqual(ModuleCoverageCase().url, "")

    def test_serializers_keep_read_only_response_fields_without_revision(self):
        for serializer in (ModuleCoverageCaseSerializer(), ModuleCoverageInterfaceSnapshotSerializer()):
            for field in ("interface_name", "method", "url"):
                self.assertTrue(serializer.fields[field].read_only)
            self.assertNotIn("api_info_revision", serializer.fields)
            self.assertNotIn("api_info_revision_id", serializer.fields)

    def test_definition_search_joins_current_protocol_config(self):
        queryset = ApiQuerySelector.with_coverage_request_definition(
            ModuleCoverageInterfaceSnapshot.objects.all(),
        ).filter(definition_method__in=[0], definition_url__icontains="records")
        self.assertIn("api_info_http_config", str(queryset.query))
        self.assertNotIn("api_info_revision", str(queryset.query))

    def test_upload_requires_identity_only_and_rejects_old_revision_input(self):
        payload = ModuleCoverageInterfacePayload.model_validate({"api_info_id": 1})
        self.assertEqual(payload.api_info_id, 1)
        for data in ({}, {"api_info_id": 1, "api_info_revision_id": 2}):
            with self.subTest(data=data), self.assertRaises(ValidationError):
                ModuleCoverageInterfacePayload.model_validate(data)

    def test_upload_does_not_accept_independent_definition(self):
        for key, value in (("method", "GET"), ("url", "/records"), ("interface_name", "记录")):
            with self.subTest(key=key), self.assertRaises(ValidationError):
                ModuleCoverageInterfacePayload.model_validate({"api_info_id": 1, key: value})

    def test_mcp_upload_exposes_only_asset_identity(self):
        from src.apps.auto_api.tests.test_api_info_config import ToolRegistry
        from src.interfaces.mcp.tools.api.module_coverage import register_module_coverage_tools
        registry = ToolRegistry()
        register_module_coverage_tools(registry)
        item = ModuleCoverageInterfaceUploadItem.model_validate({
            "source_key": "record-query", "payload": {"api_info_id": 1},
        })
        with patch.object(ModuleCoverageService, "upload_interfaces", return_value={"accepted": 1}) as upload:
            result = registry.tools["batch_upsert_module_coverage_interfaces"](9, [item])
        self.assertTrue(result["success"])
        self.assertEqual(upload.call_args.args, (9, [item.model_dump(mode="json")]))
        schema = ModuleCoverageInterfacePayload.model_json_schema()
        self.assertEqual(schema["required"], ["api_info_id"])
        self.assertNotIn("api_info_revision_id", schema["properties"])

    def test_binding_tools_do_not_accept_interface_revision(self):
        import inspect
        from src.apps.auto_api.tests.test_api_info_config import ToolRegistry
        from src.interfaces.mcp.tools.api.module_coverage import register_module_coverage_tools
        registry = ToolRegistry()
        register_module_coverage_tools(registry)
        for name in ("preview_module_coverage_interface_binding", "update_module_coverage_interface_binding"):
            params = inspect.signature(registry.tools[name]).parameters
            self.assertIn("api_info_id", params)
            self.assertNotIn("api_info_revision_id", params)

    def test_upload_reads_current_asset_without_resolving_or_publishing_a_version(self):
        namespace = "src.apps.auto_api.services.coverage.parts.scan"
        api = SimpleNamespace(protocol_type="http", http_config=SimpleNamespace(method=0, url="/records"))
        query = MagicMock()
        query.filter.return_value.first.return_value = api
        with patch(namespace + ".ApiInfo.objects.select_related", return_value=query):
            result = ModuleCoverageService.resolve_uploaded_interface_definition(
                SimpleNamespace(project_product_id=3), {"api_info_id": 1},
            )
        query.filter.assert_called_once_with(id=1, project_product_id=3)
        self.assertEqual((result["method"], result["url"]), ("GET", "/records"))

    def test_unknown_or_cross_product_asset_is_rejected(self):
        namespace = "src.apps.auto_api.services.coverage.parts.scan"
        query = MagicMock()
        query.filter.return_value.first.return_value = None
        with patch(namespace + ".ApiInfo.objects.select_related", return_value=query):
            with self.assertRaises(AutoApiError):
                ModuleCoverageService.resolve_uploaded_interface_definition(
                    SimpleNamespace(project_product_id=3), {"api_info_id": 1},
                )
