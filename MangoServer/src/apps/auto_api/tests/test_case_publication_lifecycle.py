from unittest.mock import patch

from django.test import SimpleTestCase
from django.utils import timezone

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.models import ApiCase, ApiCaseDetailed, ApiCaseDetailedParameter, ApiCaseRelease, ApiInfo
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService as Service
from src.apps.auto_api.tests import test_case_list_execution as fixtures


class ApiCasePublicationLifecycleTests(SimpleTestCase):
    def setUp(self):
        fixtures.CaseListExecutionQueryTests.setUp(self)
        # 删除草稿会检查外部版本引用；在独立内存库补齐这些空表。
        tables = set(self.memory.introspection.table_names())
        with self.memory.schema_editor() as editor:
            for model in (ApiCaseRelease, ApiCaseDetailed, ApiCaseDetailedParameter):
                for relation in model._meta.related_objects:
                    related = relation.related_model
                    if related._meta.db_table not in tables:
                        editor.create_model(related)
                        tables.add(related._meta.db_table)

    restore_connection = fixtures.CaseListExecutionQueryTests.restore_connection
    trace = fixtures.CaseListExecutionQueryTests.trace
    publish = fixtures.CaseListExecutionQueryTests.publish

    def candidate(self):
        ApiInfo.objects.create(id=99, project_product=self.product, module=self.case.module, name='测试接口')
        step = ApiCaseDetailed.objects.create(release=self.draft, api_info_id=99, case_sort=1)
        ApiCaseDetailedParameter.objects.create(case_detailed=step, name='业务验证', is_test_point=True)
        frozen = Service.copy_configuration(self.draft, status='frozen')
        trace = self.trace(frozen.id)
        from django.utils import timezone
        trace.finished_at = timezone.now()
        trace.save(update_fields=['finished_at'])
        return frozen

    def submit(self, frozen):
        self.case.refresh_from_db()
        with patch('src.apps.auto_api.services.api_case.version.TestCenterQuerySelector.has_project_product_owner',
                   return_value=True), patch.object(Service, 'sync_publication_todos'):
            return Service.submit_prepublication(self.case.id, frozen.id,
                operator_id=self.case.case_people_id, expected_update_time=self.case.update_time)

    def test_submission_preserves_previous_published_version(self):
        self.publish()
        candidate = self.submit(self.candidate())
        self.release.refresh_from_db()
        self.assertEqual(self.release.status, 'published')
        self.assertEqual(candidate.status, 'prepublished')
        self.assertEqual(Service.resolve_current_published(self.case.id).release_id, self.release.id)

    def test_rejection_keeps_previous_publication_and_candidate_execution_record(self):
        self.publish()
        candidate = self.submit(self.candidate())
        with patch.object(Service, 'sync_publication_todos'):
            result = Service.revert_prepublication(self.case.id, operator_id=self.case.case_people_id)
        self.assertEqual(result.id, candidate.id)
        self.assertEqual(result.status, 'frozen')
        self.assertIsNotNone(Service.latest_validation_trace(self.case.id, candidate.id))
        self.assertEqual(Service.resolve_current_published(self.case.id).release_id, self.release.id)

    def test_approval_keeps_candidate_id_and_retires_previous_current_to_history(self):
        self.publish()
        candidate = self.submit(self.candidate())
        with patch.object(Service, 'verify_product_owner'), patch.object(Service, 'sync_publication_todos'):
            result = Service.approve_prepublication(self.case.id, operator_id=self.case.case_people_id)
        self.assertEqual(result.id, candidate.id)
        self.assertEqual(result.version_no, 2)
        self.release.refresh_from_db()
        self.assertEqual(self.release.status, 'deprecated')
        self.assertEqual(ApiCaseRelease.objects.filter(api_case=self.case, status='published').count(), 1)

    def test_batch_approval_checks_exact_candidates_before_writing_and_rolls_back_on_write_failure(self):
        self.publish()
        operator_id = self.case.case_people_id
        self.product.owners.add(operator_id)
        other_case = ApiCase.objects.create(
            project_product=self.product, module=self.case.module, case_people_id=operator_id, name='另一条用例',
        )
        first = ApiCaseRelease.objects.create(api_case=self.case, status='prepublished')
        second = ApiCaseRelease.objects.create(api_case=other_case, status='prepublished')
        for release in (first, self.release):
            trace = self.trace(str(release.id))
            trace.case_id, trace.finished_at = release.api_case_id, timezone.now()
            trace.save(update_fields=['case_id', 'finished_at'])
        items = [{'case_id': release.api_case_id, 'release_id': release.id,
                  'expected_update_time': release.api_case.update_time} for release in (first, second)]
        def approve():
            return Service.approve_prepublication_batch(
                items, operator_id=operator_id, allowed_products={self.product.id},
            )

        with patch.object(Service, 'schedule_publication_todos') as schedule:
            with self.assertRaisesRegex(AutoApiError, f'用例 #{other_case.id}.*尚未完整验证'):
                approve()
            wrong_version = self.trace(str(first.id))
            wrong_version.case_id, wrong_version.finished_at = other_case.id, timezone.now()
            wrong_version.save(update_fields=['case_id', 'finished_at'])
            with self.assertRaisesRegex(AutoApiError, f'用例 #{other_case.id}.*尚未完整验证'):
                approve()
            wrong_version.summary = {'case_release_id': second.id}
            wrong_version.save(update_fields=['summary'])
            with patch.object(ApiCase.objects, 'bulk_update', side_effect=RuntimeError('write interrupted')):
                with self.assertRaisesRegex(RuntimeError, 'write interrupted'):
                    approve()
            for release, status in ((first, 'prepublished'), (second, 'prepublished'), (self.release, 'published')):
                release.refresh_from_db()
                self.assertEqual(release.status, status)
            self.case.refresh_from_db()
            self.assertEqual(self.case.update_time, items[0]['expected_update_time'])
            schedule.assert_not_called()

            published = approve()
            self.assertEqual([(release.id, release.version_no) for release in published],
                             [(first.id, 2), (second.id, 1)])
            self.release.refresh_from_db()
            self.assertEqual(self.release.status, 'deprecated')
            self.assertEqual(ApiCaseRelease.objects.filter(status='published', published_by_id=operator_id).count(), 2)
            schedule.assert_called_once_with({self.product.id})

    def test_batch_approval_rejects_cases_outside_project_scope_and_nonowners(self):
        candidate = ApiCaseRelease.objects.create(api_case=self.case, status='prepublished')
        items = [{'case_id': self.case.id, 'release_id': candidate.id, 'expected_update_time': self.case.update_time}]
        with self.assertRaisesRegex(AutoApiError, '无法访问所选用例'):
            Service.approve_prepublication_batch(items, operator_id=self.case.case_people_id, allowed_products=set())
        self.product.owners.add(self.case.case_people_id)
        with self.assertRaises(AutoApiError) as rejected:
            Service.approve_prepublication_batch(
                items, operator_id=self.case.case_people_id + 1, allowed_products={self.product.id},
            )
        self.assertEqual(rejected.exception.details['reason_code'], 31208)
        candidate.refresh_from_db()
        self.assertEqual(candidate.status, 'prepublished')

    def test_review_and_approval_endpoints_handle_75_cases_with_batch_queries(self):
        from types import SimpleNamespace
        from uuid import uuid4

        from django.test.utils import CaptureQueriesContext
        from django.urls import resolve

        from src.apps.auto_api.enums.execution_trace import ApiCaseTraceSourceType, ApiCaseTraceStatus
        from src.apps.auto_api.models import ApiCaseExecutionTrace

        operator_id = self.case.case_people_id
        self.product.owners.add(operator_id)
        cases = ApiCase.objects.bulk_create([
            ApiCase(project_product=self.product, module=self.case.module, case_people_id=operator_id,
                    name=f'批量发布用例 {index}') for index in range(75)
        ])
        releases = ApiCaseRelease.objects.bulk_create([
            ApiCaseRelease(api_case=case, status='prepublished') for case in cases
        ])
        releases[0].front_sql = [{'sql': 'SELECT 1', 'name': '审核配置', 'password': 'fixture-secret'}]
        releases[0].save(update_fields=['front_sql'])
        now = timezone.now()
        ApiCaseExecutionTrace.objects.bulk_create([
            ApiCaseExecutionTrace(
                case_id=release.api_case_id, trace_id=uuid4().hex, test_env=0,
                source_type=ApiCaseTraceSourceType.SINGLE_CASE, status=ApiCaseTraceStatus.SUCCESS,
                started_at=now, finished_at=now, summary={'case_release_id': release.id},
            )
            for release in releases
        ])
        other_product = type(self.product).objects.create(project=self.product.project, name='不可访问的产品')
        other_module = type(self.case.module).objects.create(project_product=other_product, name='不可访问的模块')
        outside_scope = ApiCase.objects.create(
            project_product=other_product, module=other_module, case_people_id=operator_id, name='不可访问的用例',
        )
        ApiCaseRelease.objects.create(api_case=outside_scope, status='prepublished')
        trace = self.trace(self.release.id, status=ApiCaseTraceStatus.FAIL, started=timezone.now())
        trace.case_id, trace.finished_at = cases[0].id, timezone.now()
        trace.save(update_fields=['case_id', 'finished_at'])

        review_endpoint = resolve('/api/api/case/prepublication/review/batch')
        review_ids = [case.id for case in reversed(cases)] + [self.case.id, outside_scope.id, cases[0].id]
        endpoint = resolve('/api/api/case/prepublication/approve/batch')
        request = SimpleNamespace(user=SimpleNamespace(user_obj=SimpleNamespace(id=operator_id)), data={'cases': [
            {'case_id': case.id, 'release_id': release.id, 'expected_update_time': case.update_time.isoformat()}
            for case, release in zip(cases, releases, strict=True)
        ]})
        request.query_params = {'case_ids': ','.join(map(str, review_ids))}
        with (
            patch('src.apps.user.services.authorization.permission.PermissionMenuService.is_effective_super_admin',
                  return_value=False),
            patch('src.apps.user.services.authorization.permission.ProjectProductScopeService.can_view_all_project_data',
                  return_value=False),
            patch('src.apps.user.services.authorization.permission.ProjectProductScopeService.project_product_ids_for_user',
                  return_value={self.product.id}),
            patch.object(Service, 'schedule_publication_todos'),
        ):
            with CaptureQueriesContext(self.memory) as review_queries:
                review = getattr(review_endpoint.func.cls(), review_endpoint.func.actions['get'])(request)
            with CaptureQueriesContext(self.memory) as queries:
                response = getattr(endpoint.func.cls(), endpoint.func.actions['post'])(request)
        self.assertEqual(review.data['code'], 200, review.data)
        rows = review.data['data']
        self.assertEqual([row['id'] for row in rows], review_ids[:75])
        self.assertEqual([row['release_id'] for row in rows], [release.id for release in reversed(releases)])
        self.assertTrue(all(row['status'] == ApiCaseTraceStatus.SUCCESS and not row['eligibility_reasons'] for row in rows))
        self.assertEqual(rows[-1]['expected_update_time'], cases[0].update_time.isoformat())
        self.assertEqual(rows[-1]['sql_count'], 1)
        self.assertEqual(rows[-1]['configuration_details'][0]['configuration']['sql'], 'SELECT 1')
        self.assertNotIn('fixture-secret', repr(rows))
        self.assertLess(len(review_queries), 12)
        self.assertEqual(response.data['code'], 200, response.data)
        self.assertEqual(response.data['data'], [
            {'case_id': case.id, 'release_id': release.id, 'version_no': 1}
            for case, release in zip(cases, releases, strict=True)
        ])
        self.assertLess(len(queries), 15)

    def test_restoring_history_copies_configuration_without_overwriting_case_metadata(self):
        frozen = self.candidate()
        self.case.name = '当前管理名称'
        self.case.save(update_fields=['name'])
        self.case.refresh_from_db()
        restored = Service.checkout_to_editing(self.case.id, frozen.id,
            operator_id=self.case.case_people_id, expected_update_time=self.case.update_time)
        self.assertNotEqual(restored.id, frozen.id)
        self.assertEqual(restored.parent_version_id, frozen.id)
        self.assertEqual(restored.status, 'draft')
        self.assertEqual(restored.steps.count(), frozen.steps.count())
        self.case.refresh_from_db()
        self.assertEqual(self.case.name, '当前管理名称')
        self.assertTrue(ApiCaseRelease.objects.filter(pk=frozen.id).exists())
