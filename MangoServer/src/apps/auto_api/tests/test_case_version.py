"""关系化版本回归；数据库操作仅在独立 SQLite 内存库内执行。

旧快照 checksum/复用修订/请求头内容冻结由独立版本身份和配置隔离替代。
发布、CRUD、MCP、统计和执行的关联入口另由 lifecycle、list_execution、
prepublication_*、endpoint_permissions、api_test_points 和 shared_business_logic 覆盖。
"""
from unittest.mock import patch

from django.test import SimpleTestCase
from django.utils import timezone

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.models import ApiCase, ApiCaseDetailed, ApiCaseDetailedParameter, ApiCaseRelease, ApiHeaders, ApiInfo, ApiInfoRelease
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService as Versions
from src.apps.auto_api.services.api_case.runtime import ApiCaseRuntimeService
from src.apps.auto_api.services.api_case.copying import ApiCaseCopyService
from src.apps.auto_api.services.api_case.mutation import ApiCaseAggregateMutationService
from src.apps.auto_api.tests import test_case_publication_lifecycle as lifecycle


class ApiCaseVersionTests(SimpleTestCase):
    setUpDatabase = lifecycle.ApiCasePublicationLifecycleTests.setUp
    restore_connection = lifecycle.ApiCasePublicationLifecycleTests.restore_connection
    trace = lifecycle.ApiCasePublicationLifecycleTests.trace
    publish = lifecycle.ApiCasePublicationLifecycleTests.publish

    def setUp(self):
        self.setUpDatabase()
        self.api = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='接口')
        from src.apps.auto_api.tests.info_version_fixtures import http_version
        self.revision = http_version(self.api, configuration={'method': 1, 'url': '/v1/items',
            'headers': {'X-Source': 'pinned'}, 'body_type': 'json'})
        self.step = ApiCaseDetailed.objects.create(release=self.draft, api_info=self.api,
            api_info_release=self.revision, case_sort=1)
        self.parameter = ApiCaseDetailedParameter.objects.create(case_detailed=self.step, name='业务验证',
            is_test_point=True, body_config={'body': {'value': 'original'}})
        verifier = patch('src.apps.auto_api.services.api_info.version.ApiInfoVersionService.verify_version')
        verifier.start()
        self.addCleanup(verifier.stop)

    def token(self):
        self.case.refresh_from_db()
        return self.case.update_time.isoformat()

    def freeze(self):
        return Versions.freeze(self.case.id, operator_id=self.case.case_people_id)

    def submit(self, candidate):
        trace = self.trace(candidate.id)
        trace.finished_at = timezone.now()
        trace.save(update_fields=['finished_at'])
        with patch('src.apps.auto_api.services.api_case.version.TestCenterQuerySelector.has_project_product_owner',
                   return_value=True), patch.object(Versions, 'sync_publication_todos'):
            return Versions.submit_prepublication(self.case.id, candidate.id,
                operator_id=self.case.case_people_id, expected_update_time=self.token())

    def test_freeze_creates_independent_relational_configuration(self):
        frozen = self.freeze()
        step = frozen.steps.get()
        parameter = step.parameters.get()
        self.assertNotEqual(step.id, self.step.id)
        self.assertNotEqual(parameter.id, self.parameter.id)
        self.assertEqual(step.api_info_release_id, self.revision.id)
        self.assertEqual(parameter.body_config, self.parameter.body_config)
        self.assertEqual(frozen.parent_version_id, self.draft.id)

    def test_step_delete_impact_counts_only_the_selected_version(self):
        from src.interfaces.mcp.tools.api.helper_parts.impact import _api_case_step_delete_impact

        frozen = self.freeze()
        ApiCaseDetailed.objects.create(release=self.draft, api_info=self.api,
                                       api_info_release=self.revision, case_sort=2)

        impact = _api_case_step_delete_impact(self.step.id)

        self.assertEqual(impact['step']['case_id'], self.case.id)
        self.assertEqual(impact['step']['case_name'], self.case.name)
        self.assertEqual(impact['references'], {
            'case_step_count_before_delete': 2,
            'case_step_count_after_delete': 1,
        })
        self.assertEqual(impact['will_delete']['api_case_scenario_ids'], [self.parameter.id])
        self.assertEqual(self.draft.steps.count(), 2)
        self.assertEqual(frozen.steps.count(), 1)

    def test_copy_remaps_nested_resource_steps_and_comparison_uses_positions(self):
        second = ApiCaseDetailed.objects.create(release=self.draft, api_info=self.api,
            api_info_release=self.revision, case_sort=2)
        ApiCaseDetailedParameter.objects.create(case_detailed=second, name='版本更新验证')
        self.draft.resource_cleanup = [{'key': 'fixture', 'api_info_id': self.api.id,
            'trigger_step_key': f'step-{self.step.id}', 'version_updates': [
                {'trigger_step_key': f'step-{second.id}', 'api_info_id': self.api.id}]}]
        self.draft.save(update_fields=['resource_cleanup'])
        copied = Versions.copy_configuration(self.draft, status='frozen')
        steps = list(copied.steps.order_by('case_sort', 'id'))
        self.assertEqual(copied.resource_cleanup[0]['trigger_step_key'], f'step-{steps[0].id}')
        self.assertEqual(copied.resource_cleanup[0]['version_updates'][0]['trigger_step_key'], f'step-{steps[1].id}')
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.resource_cleanup[0]['version_updates'][0]['trigger_step_key'], f'step-{second.id}')
        from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
        self.assertEqual(ApiCaseVersionSelector.comparison(self.draft), ApiCaseVersionSelector.comparison(copied))

    def test_repeated_freeze_has_distinct_execution_identity_without_creating_another_draft(self):
        first, second = self.freeze(), self.freeze()
        self.assertNotEqual(first.id, second.id)
        self.assertEqual(ApiCaseRelease.objects.filter(api_case=self.case, status='draft').count(), 1)

    def test_freeze_does_not_touch_configuration_update_time(self):
        initial = self.token()
        self.freeze()
        self.assertEqual(self.token(), initial)

    def test_create_draft_returns_existing_draft(self):
        draft = Versions.create_draft(self.case.id, operator_id=None, expected_update_time=self.token())
        self.assertEqual(draft.id, self.draft.id)

    def test_no_steps_rejects_freeze_atomically(self):
        self.step.parameters.all().delete()
        self.step.delete()
        count = ApiCaseRelease.objects.count()
        with self.assertRaises(AutoApiError):
            self.freeze()
        self.assertEqual(ApiCaseRelease.objects.count(), count)

    def test_step_without_scenarios_rejects_freeze_atomically(self):
        self.step.parameters.all().delete()
        count = ApiCaseRelease.objects.count()
        with self.assertRaises(AutoApiError):
            self.freeze()
        self.assertEqual(ApiCaseRelease.objects.count(), count)

    def test_interface_revision_from_other_interface_is_rejected(self):
        other = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='其他接口')
        self.step.api_info = other
        self.step.save(update_fields=['api_info'])
        with self.assertRaises(AutoApiError):
            self.freeze()

    def test_missing_header_reference_rejects_freeze(self):
        self.parameter.headers = [999999]
        self.parameter.save(update_fields=['headers'])
        with self.assertRaises(AutoApiError):
            self.freeze()

    def test_headers_remain_id_lists_not_frozen_content(self):
        header = ApiHeaders.objects.create(project_product=self.product, key='X-Variable', value='one')
        self.draft.front_headers = [header.id]
        self.draft.save(update_fields=['front_headers'])
        frozen = self.freeze()
        header.value = 'two'
        header.save(update_fields=['value'])
        self.assertEqual(frozen.front_headers, [header.id])
        from src.apps.auto_api.selectors.case_headers import resolve_case_headers
        self.assertEqual(resolve_case_headers(self.product.id, frozen.front_headers),
                         ({'X-Variable': 'two'}, []))

    def test_runtime_reads_pinned_interface_and_frozen_scenarios(self):
        frozen = self.freeze()
        self.parameter.name = '修改草稿'
        self.parameter.body_config = {'body': {'value': 'changed'}}
        self.parameter.save(update_fields=['name', 'body_config'])
        loaded = ApiCaseRuntimeService.load(frozen.id)
        self.assertEqual(loaded.steps[0].api_info.url, '/v1/items')
        self.assertEqual(loaded.parameters_for_step(loaded.steps[0])[0].name, '业务验证')
        self.assertEqual(loaded.parameters_for_step(loaded.steps[0])[0].body_config,
                         {'body': {'value': 'original'}})

    def test_draft_runtime_requires_explicit_permission_to_load(self):
        with self.assertRaises(AutoApiError):
            ApiCaseRuntimeService.load(self.draft.id)
        self.assertEqual(ApiCaseRuntimeService.load(self.draft.id, allow_draft=True).version_id, self.draft.id)

    def test_runtime_mutation_cannot_modify_persistent_configuration(self):
        frozen = self.freeze()
        loaded = ApiCaseRuntimeService.load(frozen.id)
        parameter = loaded.parameters_for_step(loaded.steps[0])[0]
        parameter.body_config['body']['value'] = 'transient'
        persistent = frozen.steps.get().parameters.get()
        self.assertEqual(persistent.body_config['body']['value'], 'original')

    def test_draft_update_preserves_frozen_configuration_and_advances_token(self):
        frozen = self.freeze()
        token = self.token()
        Versions.update(self.case.id, self.draft.id, {'front_custom': [{'key': 'generated', 'value': 'value'}]},
            operator_id=self.case.case_people_id, expected_update_time=token)
        frozen.refresh_from_db()
        self.assertEqual(frozen.front_custom, [])
        self.assertNotEqual(self.token(), token)

    def test_stale_update_rejects_without_mutating_draft(self):
        with self.assertRaises(AutoApiError):
            Versions.update(self.case.id, self.draft.id, {'front_custom': [{'key': 'x'}]},
                operator_id=None, expected_update_time='2000-01-01T00:00:00+00:00')
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.front_custom, [])

    def test_frozen_version_rejects_ordinary_update(self):
        frozen = self.freeze()
        with self.assertRaises(AutoApiError):
            Versions.update(self.case.id, frozen.id, {'front_custom': []},
                operator_id=None, expected_update_time=self.token())

    def test_child_mutation_touches_only_main_case_and_selected_draft(self):
        frozen = self.freeze()
        token = self.token()
        def edit(version):
            parameter = version.steps.get().parameters.get()
            parameter.name = '修改'
            parameter.save(update_fields=['name', 'update_time'])
        ApiCaseAggregateMutationService.mutate(self.case.id, release_id=self.draft.id, action='test',
            expected_update_time=token, operation=edit, operator_id=self.case.case_people_id)
        self.assertNotEqual(self.token(), token)
        self.assertEqual(frozen.steps.get().parameters.get().name, '业务验证')
        self.draft.refresh_from_db()
        self.assertIn('修改', self.draft.case_flow)

    def test_candidate_blocks_child_mutation(self):
        candidate = self.submit(self.freeze())
        with self.assertRaises(AutoApiError):
            ApiCaseAggregateMutationService.mutate(self.case.id, action='test', operation=lambda _: None,
                expected_update_time=self.token())
        self.assertEqual(candidate.status, 'prepublished')

    def test_failed_draft_child_mutation_rolls_back_token_and_data(self):
        token = self.token()
        from src.apps.auto_api.exceptions.definitions import API_CASE_VERSION_BINDING_INVALID
        def edit_then_fail(version):
            version.steps.all().update(case_sort=50)
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        with self.assertRaises(AutoApiError):
            ApiCaseAggregateMutationService.mutate(self.case.id, action='test', operation=edit_then_fail,
                expected_update_time=token)
        self.step.refresh_from_db()
        self.assertEqual(self.step.case_sort, 1)
        self.assertEqual(self.token(), token)

    def test_candidate_cannot_be_deleted(self):
        candidate = self.submit(self.freeze())
        with self.assertRaises(AutoApiError):
            Versions.delete_version(self.case.id, candidate.id, operator_id=None, expected_update_time=self.token())

    def test_executed_frozen_version_cannot_be_deleted(self):
        frozen = self.freeze()
        self.trace(frozen.id)
        with self.assertRaises(AutoApiError):
            Versions.delete_version(self.case.id, frozen.id, operator_id=None, expected_update_time=self.token())
        self.assertTrue(ApiCaseRelease.objects.filter(pk=frozen.id).exists())

    def test_unreferenced_frozen_version_is_physically_deleted(self):
        frozen = self.freeze()
        Versions.delete_version(self.case.id, frozen.id, operator_id=None, expected_update_time=self.token())
        self.assertFalse(ApiCaseRelease.objects.filter(pk=frozen.id).exists())
        self.assertFalse(ApiCaseDetailed.objects.filter(release_id=frozen.id).exists())

    def test_copy_case_has_draft_only_and_independent_children(self):
        self.publish()
        copied = ApiCaseCopyService.copy(self.case.id, operator_id=self.case.case_people_id)
        draft = copied.versions.get()
        self.assertEqual(draft.status, 'draft')
        self.assertIsNone(draft.parent_version_id)
        self.assertTrue(copied.name.startswith('(副本)'))
        self.assertNotEqual(draft.steps.get().id, self.step.id)

    def test_foreign_version_cannot_be_loaded_under_another_case(self):
        frozen = self.freeze()
        copied = ApiCaseCopyService.copy(self.case.id)
        with self.assertRaises(AutoApiError):
            Versions.resolve_release(copied.id, frozen.id)

    def test_superseded_or_modified_config_cannot_use_previous_execution_evidence(self):
        frozen = self.freeze()
        self.parameter.name = '新的测试目标'
        self.parameter.save(update_fields=['name'])
        with self.assertRaises(AutoApiError):
            self.submit(frozen)

    def test_retired_version_cannot_be_selected_for_new_execution(self):
        frozen = self.freeze()
        frozen.status = 'retired'
        frozen.save(update_fields=['status'])
        with self.assertRaises(AutoApiError):
            Versions.resolve_release(self.case.id, frozen.id)

    def test_test_point_revision_does_not_change_other_frozen_fields(self):
        frozen = self.freeze()
        parameter = frozen.steps.get().parameters.get()
        body = parameter.body_config.copy()
        Versions.set_test_point(self.case.id, frozen.id, parameter.id, False,
            operator_id=self.case.case_people_id, expected_update_time=self.token())
        parameter.refresh_from_db()
        self.assertIs(parameter.is_test_point, False)
        self.assertEqual(parameter.body_config, body)
        self.parameter.refresh_from_db()
        self.assertIs(self.parameter.is_test_point, True)
