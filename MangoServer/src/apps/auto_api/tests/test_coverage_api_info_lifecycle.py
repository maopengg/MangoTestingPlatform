from django.db.models.deletion import ProtectedError
from django.test import TestCase

from src.apps.auto_api.api.serializers.module_coverage_case import ModuleCoverageCaseSerializer
from src.apps.auto_api.api.serializers.module_coverage_interface import ModuleCoverageInterfaceSnapshotSerializer
from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.models import ApiInfo, ApiInfoHttpConfig, ApiInfoRevision, ApiInfoRelease, ModuleCoverageCase, ModuleCoverageInterfaceSnapshot
from src.apps.auto_api.selectors.querysets import ApiQuerySelector
from src.apps.auto_api.services.api_info.runtime import ApiInfoRuntimeService
from src.apps.auto_api.services.api_info.version import ApiInfoRevisionService
from src.apps.auto_api.services.coverage.module_coverage import ModuleCoverageService as Service
from src.apps.auto_api.tests.test_module_coverage import valid_interface_payload, valid_payload
from src.apps.test_center.models import Project, ProjectProduct, ProductModule


class CoverageApiInfoLifecycleTests(TestCase):
    def setUp(self):
        project = Project.objects.create(name='测试项目')
        self.product = ProjectProduct.objects.create(project=project, name='服务')
        root = ProductModule.objects.create(project_product=self.product, name='一级', level=1)
        parent = ProductModule.objects.create(project_product=self.product, name='二级', parent=root, level=2)
        self.owner = ProductModule.objects.create(project_product=self.product, name='归属', parent=parent, level=3)
        self.consumer = ProductModule.objects.create(project_product=self.product, name='消费', parent=parent, level=3)
        self.api, self.revision = self.asset()

    def asset(self, name='查询记录'):
        api = ApiInfo.objects.create(project_product=self.product, module=self.owner,
                                     name=name, url='/records', protocol_type='http')
        ApiInfoHttpConfig.objects.create(api_info=api, url='/records', method=1, body_type='json')
        payload = ApiInfoRuntimeService.capture_revision_payload(api)
        revision = ApiInfoRevision.objects.create(api_info=api, revision_no=1, payload=payload,
                                                   checksum=ApiInfoRevisionService.checksum(payload))
        return api, revision

    def scan(self, key, inventory=False, cases=0):
        return Service.create_scan({
            'project_product_id': self.product.id, 'module_id': self.consumer.id,
            'repository_key': 'backend', 'repository_name': 'backend', 'branch': 'main',
            'commit_sha': 'a' * 40, 'idempotency_key': key,
            'expected_interface_count': 1, 'expected_case_count': cases, 'inventory_only': inventory,
        })

    def item(self, inventory=False):
        payload = valid_interface_payload()
        payload.update(api_info_id=self.api.id)
        if inventory:
            for key in ('mermaid', 'node_ids', 'branch_ids'):
                payload.pop(key)
        return {'source_key': valid_payload()['interface_source_key'], 'payload': payload}

    def test_analysis_upload_apply_and_read_without_definition_columns(self):
        scan = self.scan('analysis', cases=1)
        Service.upload_interfaces(scan.id, [self.item()])
        Service.upload_cases(scan.id, [{'source_key': 'scenario', 'payload': valid_payload()}])
        self.assertTrue(Service.validation(scan)['valid'])
        Service.complete_scan(scan.id)
        interface = ModuleCoverageInterfaceSnapshot.objects.get(is_current=True)
        case = ModuleCoverageCase.objects.get()
        for data in (ModuleCoverageInterfaceSnapshotSerializer(interface).data, ModuleCoverageCaseSerializer(case).data):
            self.assertEqual((data['interface_name'], data['method'], data['url']), ('查询记录', 'POST', '/records'))
        self.assertTrue({'method', 'url', 'interface_name'}.isdisjoint(case.current_snapshot.payload))
        self.assertEqual(interface.api_info.module_id, self.owner.id)
        self.assertEqual(interface.module_id, self.consumer.id)

    def test_inventory_retry_and_manual_assets_remain_independent(self):
        self.asset('手动新增接口')
        scan = self.scan('inventory', inventory=True)
        self.assertEqual(Service.upload_interfaces(scan.id, [self.item(True)])['created'], 1)
        self.api.name = '改名后接口'
        self.api.save(update_fields=['name'])
        self.assertEqual(Service.upload_interfaces(scan.id, [self.item(True)])['unchanged'], 1)
        Service.complete_scan(scan.id)
        self.assertEqual(ApiInfo.objects.count(), 2)
        self.assertEqual(ModuleCoverageInterfaceSnapshot.objects.count(), 1)

    def test_unpublished_asset_without_any_revision_supports_full_scan(self):
        self.revision.delete()
        self.assertFalse(ApiInfoRevision.objects.exists())
        scan = self.scan('identity-only', cases=1)
        Service.upload_interfaces(scan.id, [self.item()])
        Service.upload_cases(scan.id, [{'source_key': 'identity-scenario', 'payload': valid_payload()}])
        self.assertTrue(Service.validation(scan)['valid'])
        Service.complete_scan(scan.id)
        self.assertEqual(ModuleCoverageInterfaceSnapshot.objects.get().api_info_id, self.api.id)
        self.assertFalse(ApiInfoRevision.objects.exists())
        self.assertFalse(ApiInfoRelease.objects.exists())

    def test_identity_definition_and_search_follow_api_info_editing_changes(self):
        scan = self.scan('history', inventory=True)
        Service.upload_interfaces(scan.id, [self.item(True)])
        Service.complete_scan(scan.id)
        ApiInfoHttpConfig.objects.filter(api_info=self.api).update(url='/new-path', method=0)
        self.api.url = '/new-path'
        self.api.save(update_fields=['url'])
        rows = ApiQuerySelector.with_coverage_request_definition(ModuleCoverageInterfaceSnapshot.objects.all())
        self.assertEqual(rows.filter(definition_method__in=[0], definition_url__icontains='new-path').count(), 1)
        snapshot = ModuleCoverageInterfaceSnapshot.objects.get()
        self.assertEqual((snapshot.method, snapshot.url), ('GET', '/new-path'))

    def test_revision_input_and_cross_product_asset_are_rejected(self):
        other_api, other_revision = self.asset('另一个接口')
        scan = self.scan('mismatch', inventory=True)
        item = self.item(True)
        item['payload']['api_info_revision_id'] = other_revision.id
        with self.assertRaises(AutoApiError):
            Service.upload_interfaces(scan.id, [item])
        self.assertFalse(scan.interface_snapshots.exists())
        other_product = ProjectProduct.objects.create(project=self.product.project, name='另一产品')
        other_api.project_product = other_product
        other_api.save(update_fields=['project_product'])
        item['payload'].pop('api_info_revision_id')
        item['payload'].update(api_info_id=other_api.id)
        with self.assertRaises(AutoApiError):
            Service.upload_interfaces(scan.id, [item])

    def test_case_first_upload_is_rejected_without_creating_orphan(self):
        scan = self.scan('case-first', cases=1)
        with self.assertRaises(AutoApiError):
            Service.upload_cases(scan.id, [{'source_key': 'scenario', 'payload': valid_payload()}])
        self.assertFalse(ModuleCoverageCase.objects.exists())

    def test_coverage_protects_identity_but_does_not_reference_interface_revision(self):
        scan = self.scan('protected', inventory=True)
        Service.upload_interfaces(scan.id, [self.item(True)])
        self.revision.delete()
        with self.assertRaises(ProtectedError):
            self.api.delete()

    def test_binding_correction_creates_snapshot_without_changing_owner_or_history(self):
        scan = self.scan('correction', inventory=True)
        Service.upload_interfaces(scan.id, [self.item(True)])
        Service.complete_scan(scan.id)
        previous = ModuleCoverageInterfaceSnapshot.objects.get(is_current=True)
        replacement, revision = self.asset('已核对接口')
        result = Service.update_interface_binding(previous.id, replacement.id)
        self.assertTrue(result['applied'])
        previous.refresh_from_db()
        self.assertEqual(previous.api_info_id, self.api.id)
        current = ModuleCoverageInterfaceSnapshot.objects.get(is_current=True)
        self.assertEqual(current.api_info_id, replacement.id)
        self.assertEqual(current.module_id, self.consumer.id)
        replacement.refresh_from_db()
        self.assertEqual(replacement.module_id, self.owner.id)
