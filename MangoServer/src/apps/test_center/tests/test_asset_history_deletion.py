from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from django.db import connections, transaction
from django.db.backends.sqlite3.base import DatabaseWrapper
from django.db.models.deletion import get_candidate_relations_to_delete
from django.http import QueryDict
from django.test import override_settings

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.models import (
    ApiInfo, ModuleCoverageCase, ModuleCoverageCaseSnapshot, ModuleCoverageInterfaceSnapshot,
    ModuleCoverageModuleInterface, ModuleCoverageScan,
)
from src.apps.auto_api.services.coverage.deletion import remove_api_info_coverage, remove_scope_coverage
from src.apps.evaluation.api.views.case import CaseViews
from src.apps.evaluation.models import (
    EvaluationCase, EvaluationCaseExecution, EvaluationDataset, EvaluationDatasetVersion,
    EvaluationGradeResult, EvaluationItemResult,
)
from src.apps.evaluation.selectors.querysets import EvaluationQuerySelector
from src.apps.perf.exceptions import PerfError
from src.apps.perf.models import PerfBaseline, PerfRun, PerfScenario
from src.apps.test_center.models import ProductModule, Project, ProjectProduct


class AssetHistoryDeletionTests(TestCase):
    def setUp(self):
        memory = DatabaseWrapper({
            'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:', 'OPTIONS': {},
            'TIME_ZONE': None, 'CONN_MAX_AGE': 0, 'CONN_HEALTH_CHECKS': False,
            'AUTOCOMMIT': True, 'ATOMIC_REQUESTS': False,
        }, alias='default')
        self.addCleanup(connections.__setitem__, 'default', connections['default'])
        self.addCleanup(memory.close)
        connections['default'] = memory
        settings = override_settings(
            DATABASE_ROUTERS=[],
            CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}},
        )
        settings.enable()
        self.addCleanup(settings.disable)

        models = set()
        pending = [ModuleCoverageCaseSnapshot, ModuleCoverageInterfaceSnapshot, ModuleCoverageModuleInterface,
                   EvaluationGradeResult, PerfBaseline]
        while pending:
            model = pending.pop()
            if model in models:
                continue
            models.add(model)
            pending.extend(field.remote_field.model for field in model._meta.local_fields if field.is_relation)
        with memory.schema_editor() as editor:
            for model in models:
                editor.create_model(model)
        collector = patch('django.db.models.deletion.get_candidate_relations_to_delete',
                          side_effect=lambda options: [relation for relation in get_candidate_relations_to_delete(options)
                                                       if relation.related_model in models])
        collector.start()
        self.addCleanup(collector.stop)
        project = Project.objects.create(name='测试项目')
        self.product = ProjectProduct.objects.create(project=project, name='测试产品')
        self.module = ProductModule.objects.create(project_product=self.product, name='目标模块')
        self.other = ProductModule.objects.create(project_product=self.product, name='其他模块')

    def scan(self, status='completed'):
        return ModuleCoverageScan.objects.create(
            project_product=self.product, module=self.module, repository_key='repo', repository_name='repo',
            branch='main', commit_sha='example', expected_case_count=0, idempotency_key='test-scan', status=status,
        )

    def interface_snapshot(self, scan, api_info):
        interface = ModuleCoverageModuleInterface.objects.create(
            project_product=self.product, module=self.module, repository_key='repo', branch='main',
            source_key='source', source_key_hash='source', api_info=api_info, api_info_binding_status='bound',
            first_seen_scan=scan, last_seen_scan=scan,
        )
        snapshot = ModuleCoverageInterfaceSnapshot.objects.create(
            scan=scan, project_product=self.product, module=self.module, module_interface=interface,
            repository_key='repo', branch='main', source_key='source', source_key_hash='source',
            api_info=api_info, content_hash='example', submitted_hash='example', sync_action='created',
        )
        return interface, snapshot

    def test_api_info_history_cleanup_preserves_other_coverage_and_waits_for_active_scan(self):
        api_info = ApiInfo.objects.create(project_product=self.product, module=self.module, name='示例接口')
        scan = self.scan(status='uploading')
        interface, snapshot = self.interface_snapshot(scan, api_info)
        with self.assertRaises(AutoApiError), transaction.atomic():
            remove_api_info_coverage(api_info.pk, using='default')
        self.assertTrue(ModuleCoverageInterfaceSnapshot.objects.filter(pk=snapshot.pk).exists())

        scan.status = 'completed'
        scan.save(update_fields=['status'])
        with transaction.atomic():
            remove_api_info_coverage(api_info.pk, using='default')
        interface.refresh_from_db()
        self.assertIsNone(interface.api_info_id)
        self.assertEqual(interface.api_info_binding_status, 'unbound')
        self.assertFalse(ModuleCoverageInterfaceSnapshot.objects.filter(pk=snapshot.pk).exists())
        self.assertTrue(ModuleCoverageScan.objects.filter(pk=scan.pk).exists())

    def test_module_cleanup_preserves_another_modules_case_and_shared_scan(self):
        scan = self.scan()
        api_info = ApiInfo.objects.create(project_product=self.product, module=self.other, name='其他模块接口')
        interface, snapshot = self.interface_snapshot(scan, api_info)
        case = ModuleCoverageCase.objects.create(
            project_product=self.product, module=self.other, repository_key='repo', branch='main',
            source_key='case', source_key_hash='case', first_seen_scan=scan, last_seen_scan=scan,
            module_interface=interface,
        )
        case_snapshot = ModuleCoverageCaseSnapshot.objects.create(
            scan=scan, coverage_case=case, interface_snapshot=snapshot, content_hash='example',
            submitted_hash='example', sync_action='created',
        )
        with transaction.atomic():
            remove_scope_coverage(project_product_id=self.product.pk, module_id=self.module.pk, using='default')
        scan.refresh_from_db()
        case_snapshot.refresh_from_db()
        case.refresh_from_db()
        self.assertIsNone(scan.module_id)
        self.assertIsNone(case.module_interface_id)
        self.assertIsNone(case_snapshot.interface_snapshot_id)
        self.assertTrue(ApiInfo.objects.filter(pk=api_info.pk).exists())

    def test_performance_scenario_waits_for_running_run_then_deletes_its_history(self):
        scenario = PerfScenario.objects.create(project_product=self.product, module=self.module, name='示例场景')
        run = PerfRun.objects.create(scenario=scenario, project_product=self.product, module=self.module,
                                     name='示例运行', test_env=0, status='running')
        baseline = PerfBaseline.objects.create(scenario=scenario, run=run, name='示例基线', engine='k6')
        with self.assertRaises(PerfError):
            scenario.delete()
        self.assertTrue(PerfBaseline.objects.filter(pk=baseline.pk).exists())
        run.status = 'completed'
        run.save(update_fields=['status'])
        scenario.delete()
        self.assertFalse(PerfRun.objects.filter(pk=run.pk).exists())
        self.assertFalse(PerfBaseline.objects.filter(pk=baseline.pk).exists())

    def test_evaluation_delete_using_query_parameter_removes_only_terminal_execution_history(self):
        dataset = EvaluationDataset.objects.create(name='示例数据集')
        version = EvaluationDatasetVersion.objects.create(dataset=dataset, version_no=1)
        case = EvaluationCase.objects.create(project_product=self.product, name='示例评测')
        run = EvaluationCaseExecution.objects.create(case=case, dataset_version=version, status='running', test_env=0)
        request = SimpleNamespace(query_params=QueryDict(f'id={case.pk}'), data={}, user=None)
        with patch.object(EvaluationQuerySelector, 'cases', return_value=EvaluationCase.objects.all()):
            self.assertEqual(CaseViews().delete(request).data['code'], 62024)
            run.status = 'completed'
            run.save(update_fields=['status'])
            self.assertEqual(CaseViews().delete(request).data['code'], 200)
        self.assertFalse(EvaluationCaseExecution.objects.filter(pk=run.pk).exists())
        self.assertTrue(EvaluationDatasetVersion.objects.filter(pk=version.pk).exists())
