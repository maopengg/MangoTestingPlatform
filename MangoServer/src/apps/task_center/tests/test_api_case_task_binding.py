"""任务绑定使用关系化版本；作用域、固定/跟随策略在独立内存库验证。"""
from types import SimpleNamespace

from django.test import SimpleTestCase

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.models import ApiCaseRelease
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService as Versions
from src.apps.auto_api.tests import test_case_publication_lifecycle as fixtures
from src.apps.task_center.models import Tasks, TasksDetails, TimeTasks
from src.apps.task_center.services.selection.api_case_binding import ApiCaseTaskBindingService as Binding
from src.apps.test_center.models import ProductModule, ProjectProduct


class ApiCaseTaskBindingServiceTests(SimpleTestCase):
    restore_connection = fixtures.ApiCasePublicationLifecycleTests.restore_connection
    publish = fixtures.ApiCasePublicationLifecycleTests.publish

    def setUp(self):
        fixtures.ApiCasePublicationLifecycleTests.setUp(self)
        existing = set(self.memory.introspection.table_names())
        with self.memory.schema_editor() as editor:
            for model in (TimeTasks, Tasks):
                if model._meta.db_table not in existing:
                    editor.create_model(model)
        self.memory.disable_constraint_checking()
        self.task = Tasks.objects.create(project_product=self.product, module=self.case.module,
            name='定时验证', case_people=self.case.case_people, test_envs=[0])

    def bind(self):
        return Binding.bind_current_published(task_id=self.task.id, case_id=self.case.id,
                                              update_user_id=self.case.case_people_id)

    def test_unpublished_case_cannot_be_added(self):
        with self.assertRaises(AutoApiError):
            self.bind()
        self.assertEqual(TasksDetails.objects.count(), 0)

    def test_follow_current_policy_records_current_release(self):
        self.publish()
        detail, created = self.bind()
        self.assertTrue(created)
        self.assertEqual(detail.api_case_release_id, self.release.id)
        self.assertEqual(detail.version_policy, 'published')
        self.assertNotIn('api_case_revision', {field.name for field in TasksDetails._meta.concrete_fields})

    def test_selection_follows_current_published_version_without_rewriting_stored_binding(self):
        self.publish()
        detail, _ = self.bind()
        self.release.status = 'deprecated'
        self.release.save(update_fields=['status'])
        current = ApiCaseRelease.objects.create(api_case=self.case, version_no=2, status='published')
        selected = Binding.resolve_execution_selection(self.case.id, detail.version_policy, detail.api_case_release_id)
        self.assertEqual(selected.release_id, current.id)
        detail.refresh_from_db()
        self.assertEqual(detail.api_case_release_id, self.release.id)

    def test_rebinding_updates_existing_detail_without_creating_duplicate(self):
        self.publish()
        first, _ = self.bind()
        second, created = self.bind()
        self.assertFalse(created)
        self.assertEqual(first.id, second.id)
        self.assertEqual(TasksDetails.objects.count(), 1)

    def test_explicit_pinned_binding_does_not_follow_new_publication(self):
        self.publish()
        detail, _ = Binding.bind_release(task_id=self.task.id, case_id=self.case.id,
            release_id=self.release.id, update_user_id=self.case.case_people_id)
        self.release.status = 'deprecated'
        self.release.save(update_fields=['status'])
        ApiCaseRelease.objects.create(api_case=self.case, status='published', version_no=2)
        selected = Binding.resolve_execution_selection(self.case.id, detail.version_policy, detail.api_case_release_id)
        self.assertEqual(selected.release_id, self.release.id)
        self.assertEqual(detail.version_policy, 'pinned')

    def test_deprecated_published_version_can_be_explicitly_pinned(self):
        self.publish()
        self.release.status = 'deprecated'
        self.release.save(update_fields=['status'])
        detail, created = Binding.bind_release(task_id=self.task.id, case_id=self.case.id,
            release_id=self.release.id, update_user_id=None)
        self.assertTrue(created)
        self.assertEqual(detail.api_case_release_id, self.release.id)

    def test_retired_version_cannot_be_pinned(self):
        self.release.status = 'retired'
        self.release.save(update_fields=['status'])
        with self.assertRaises(AutoApiError):
            Binding.bind_release(task_id=self.task.id, case_id=self.case.id,
                release_id=self.release.id, update_user_id=None)

    def test_foreign_version_cannot_be_pinned(self):
        from src.apps.auto_api.models import ApiCase
        other = ApiCase.objects.create(project_product=self.product, module=self.case.module,
                                        case_people=self.case.case_people, name='其他用例')
        foreign = ApiCaseRelease.objects.create(api_case=other, status='published', version_no=1)
        with self.assertRaises(AutoApiError):
            Binding.bind_release(task_id=self.task.id, case_id=self.case.id,
                release_id=foreign.id, update_user_id=None)

    def test_task_product_scope_rejects_other_product(self):
        self.publish()
        other = ProjectProduct.objects.create(project=self.product.project, name='其他产品')
        self.task.project_product = other
        self.task.save(update_fields=['project_product'])
        with self.assertRaises(AutoApiError):
            self.bind()

    def test_task_module_scope_rejects_unrelated_case(self):
        self.publish()
        self.case.module = ProductModule.objects.create(project_product=self.product, name='其他模块')
        self.case.save(update_fields=['module'])
        with self.assertRaises(AutoApiError):
            self.bind()

    def test_task_without_module_accepts_case_in_its_product(self):
        self.publish()
        self.task.module = None
        self.task.save(update_fields=['module'])
        detail, created = self.bind()
        self.assertTrue(created)
        self.assertEqual(detail.api_case_id, self.case.id)

    def test_report_retry_reads_saved_task_policy(self):
        self.publish()
        self.bind()
        detail = SimpleNamespace(case_id=self.case.id, test_suite=SimpleNamespace(tasks_id=self.task.id))
        self.assertEqual(Binding.report_detail_version_policy(detail), 'published')
        TasksDetails.objects.filter(task_id=self.task.id).update(version_policy='pinned')
        self.assertEqual(Binding.report_detail_version_policy(detail), 'pinned')

    def test_legacy_policy_normalizes_to_published_without_changing_labels(self):
        for value in (None, '', 'unpublished', 'published'):
            self.assertEqual(Binding.normalize_version_policy(value), 'published')
        self.assertEqual(Binding.normalize_version_policy('pinned'), 'pinned')
        self.assertEqual(self.case.scenario_tags, [])
