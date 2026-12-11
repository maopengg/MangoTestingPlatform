from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from src.apps.auto_api.models import ApiCase, ApiCaseDetailed, ApiCaseDetailedParameter, ApiCaseRelease, ApiInfo
from src.apps.auto_api.api.views.api_case import ApiCaseViews
from src.apps.auto_api.selectors.case_configuration import ApiCaseConfigurationSelector as Selector
from src.apps.auto_api.tests import test_case_publication_lifecycle as fixtures
from src.apps.system.services.configuration.system_config import SystemConfigService


class ApiCaseConfigurationTests(SimpleTestCase):
    restore_connection = fixtures.ApiCasePublicationLifecycleTests.restore_connection
    publish = fixtures.ApiCasePublicationLifecycleTests.publish

    def setUp(self):
        fixtures.ApiCasePublicationLifecycleTests.setUp(self)
        scope = patch.object(Selector, 'scoped_cases',
            side_effect=lambda ids, user: ApiCase.objects.filter(pk__in=ids) if user else ApiCase.objects.none())
        scope.start()
        self.addCleanup(scope.stop)

    def summary(self, **kwargs):
        return Selector.collect([self.case.id], user=object(), **kwargs)[self.case.id]

    def test_empty_draft_has_one_case_fallback_without_configuration_payload(self):
        summary = self.summary(include_test_points=True)
        self.assertEqual(summary['release_id'], self.draft.id)
        self.assertEqual(summary['test_point_count'], 1)
        self.assertEqual(summary['sql_count'], 0)

    def test_formal_version_does_not_fall_back_to_draft_sql(self):
        self.publish()
        self.draft.front_sql = [{'sql': 'select 1'}]
        self.draft.save(update_fields=['front_sql'])
        summary = self.summary()
        self.assertEqual(summary['release_id'], self.release.id)
        self.assertEqual(summary['sql_count'], 0)

    def test_candidate_takes_precedence_over_published_and_editing(self):
        self.publish()
        candidate = ApiCaseRelease.objects.create(api_case=self.case, status='prepublished',
                                                  front_sql=[{'sql': 'select 1'}])
        summary = self.summary()
        self.assertEqual(summary['release_id'], candidate.id)
        self.assertEqual(summary['sql_count'], 1)

    def test_count_uses_marked_scenarios_and_parameter_groups_only_in_selected_version(self):
        info = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='接口')
        self.publish()
        for version, marked in ((self.draft, 5), (self.release, 2)):
            step = ApiCaseDetailed.objects.create(release=version, api_info=info)
            for i in range(marked):
                ApiCaseDetailedParameter.objects.create(case_detailed=step, name=str(i), is_test_point=True)
        self.release.parametrize = [{}, {}, {}]
        self.release.save(update_fields=['parametrize'])
        self.assertEqual(self.summary(include_test_points=True)['test_point_count'], 6)

    def test_missing_or_unscoped_case_returns_no_configuration(self):
        self.assertEqual(Selector.collect([self.case.id], user=None), {})
        self.assertEqual(Selector.collect([999999], user=object()), {})

    def test_list_exposes_marked_test_points_with_reporting_disabled(self):
        info = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='接口')
        step = ApiCaseDetailed.objects.create(release=self.draft, api_info=info)
        ApiCaseDetailedParameter.objects.create(case_detailed=step, name='验证场景', is_test_point=True)
        ApiCaseDetailedParameter.objects.create(case_detailed=step, name='辅助场景', is_test_point=False)
        request = SimpleNamespace(query_params={'case_ids': str(self.case.id), 'include_test_points': 'true'},
                                  user=SimpleNamespace(user_obj=object()))
        with patch.object(SystemConfigService, 'get', return_value=False):
            response = ApiCaseViews.configuration_summary.__wrapped__(ApiCaseViews(), request)
        self.assertFalse(response.data['data']['test_point_counting_enabled'])
        self.assertEqual(response.data['data']['items'][0]['test_point_scene_count'], 1)
