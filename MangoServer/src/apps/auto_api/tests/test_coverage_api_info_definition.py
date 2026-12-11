from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from pydantic import ValidationError

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.models import (
    ApiInfo, ModuleCoverageCase, ModuleCoverageCaseSnapshot,
    ModuleCoverageInterfaceSnapshot, ModuleCoverageModuleInterface,
)
from src.apps.auto_api.api.serializers.module_coverage_case import ModuleCoverageCaseSerializer
from src.apps.auto_api.api.serializers.module_coverage_interface import ModuleCoverageInterfaceSnapshotSerializer
from src.apps.auto_api.selectors.querysets import ApiQuerySelector
from src.apps.auto_api.schemas.module_coverage import ModuleCoverageInterfacePayload, ModuleCoverageInterfaceUploadItem
from src.apps.auto_api.services.coverage.module_coverage import ModuleCoverageService
from src.apps.auto_api.tests.info_version_fixtures import http_version
from src.apps.test_center.models import ProductModule, Project, ProjectProduct


class CoverageApiInfoDefinitionTests(SimpleTestCase):
    @staticmethod
    def interface_snapshot():
        api = ApiInfo(id=1, name="记录查询", module_id=5, project_product_id=3)
        snapshot = ModuleCoverageInterfaceSnapshot(id=4, api_info=api)
        snapshot.definition_method, snapshot.definition_url = 1, '/records'
        return snapshot

    def test_coverage_models_do_not_store_definitions_or_interface_revisions(self):
        for model in (ModuleCoverageCase, ModuleCoverageInterfaceSnapshot, ModuleCoverageModuleInterface):
            fields = {field.name for field in model._meta.concrete_fields}
            self.assertFalse(fields & {"interface_name", "method", "url", "api_info_release"})

    def test_interface_definition_follows_api_info_without_a_revision(self):
        snapshot = self.interface_snapshot()
        self.assertEqual((snapshot.interface_name, snapshot.method, snapshot.url),
                         ("记录查询", "POST", "/records"))
        snapshot.api_info.name = "新的名称"
        snapshot.definition_method = 0
        snapshot.definition_url = "/editing-path"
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
            self.assertNotIn("api_info_release", serializer.fields)
            self.assertNotIn("api_info_release_id", serializer.fields)

    def test_definition_search_joins_current_protocol_config(self):
        queryset = ApiQuerySelector.with_coverage_request_definition(
            ModuleCoverageInterfaceSnapshot.objects.all(),
        ).filter(definition_method__in=[0], definition_url__icontains="records")
        self.assertIn("api_info_http_config", str(queryset.query))
        self.assertIn("api_info_release", str(queryset.query))
        self.assertNotIn("api_info_revision", str(queryset.query))

    def test_upload_requires_identity_only_and_rejects_old_revision_input(self):
        payload = ModuleCoverageInterfacePayload.model_validate({"api_info_id": 1})
        self.assertEqual(payload.api_info_id, 1)
        for data in ({}, {"api_info_id": 1, "api_info_release_id": 2}):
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
        self.assertNotIn("api_info_release_id", schema["properties"])

    def test_binding_tools_do_not_accept_interface_revision(self):
        import inspect
        from src.apps.auto_api.tests.test_api_info_config import ToolRegistry
        from src.interfaces.mcp.tools.api.module_coverage import register_module_coverage_tools
        registry = ToolRegistry()
        register_module_coverage_tools(registry)
        for name in ("preview_module_coverage_interface_binding", "update_module_coverage_interface_binding"):
            params = inspect.signature(registry.tools[name]).parameters
            self.assertIn("api_info_id", params)
            self.assertNotIn("api_info_release_id", params)

class CoverageApiInfoUploadTests(TestCase):
    def setUp(self):
        project = Project.objects.create(name="模块覆盖测试项目")
        self.product = ProjectProduct.objects.create(project=project, name="覆盖服务")
        module = ProductModule.objects.create(project_product=self.product, name="记录模块", level=3)
        self.api = ApiInfo.objects.create(project_product=self.product, module=module, name="查询记录")
        http_version(self.api, status="draft", configuration={"method": 0, "url": "/records"})
        http_version(self.api, status="published", version_no=1,
                     configuration={"method": 1, "url": "/published-records"})

    def test_mcp_inventory_upload_uses_current_draft_and_accepts_retries(self):
        from src.apps.auto_api.tests.test_api_info_config import ToolRegistry
        from src.interfaces.mcp.tools.api.module_coverage import register_module_coverage_tools

        scan = ModuleCoverageService.create_scan({
            "project_product_id": self.product.id,
            "repository_key": "backend",
            "branch": "main",
            "commit_sha": "a" * 40,
            "idempotency_key": "coverage-current-draft",
            "scope_type": "module",
            "module_id": self.api.module_id,
            "expected_case_count": 0,
            "expected_interface_count": 1,
            "inventory_only": True,
        })
        registry = ToolRegistry()
        register_module_coverage_tools(registry)
        upload = registry.tools["batch_upsert_module_coverage_interfaces"]
        item = ModuleCoverageInterfaceUploadItem.model_validate({
            "source_key": "get:/records",
            "payload": {"api_info_id": self.api.id},
        })

        self.assertEqual(upload(scan.id, [item])["data"]["created"], 1)
        self.assertEqual(upload(scan.id, [item])["data"]["unchanged"], 1)
        snapshot = ApiQuerySelector.with_coverage_request_definition(
            ModuleCoverageInterfaceSnapshot.objects.filter(scan=scan),
        ).get()
        self.assertEqual((snapshot.api_info_id, snapshot.method, snapshot.url), (self.api.id, "GET", "/records"))
        self.assertTrue(ModuleCoverageService.validation(scan)["valid"])

    def test_unknown_or_cross_product_asset_is_rejected(self):
        other = ProjectProduct.objects.create(project=self.product.project, name="其他产品")
        for product_id, api_info_id in ((self.product.id, self.api.id + 1), (other.id, self.api.id)):
            with self.subTest(product_id=product_id, api_info_id=api_info_id), self.assertRaises(AutoApiError):
                ModuleCoverageService.resolve_uploaded_interface_definition(
                    SimpleNamespace(project_product_id=product_id), {"api_info_id": api_info_id},
                )
