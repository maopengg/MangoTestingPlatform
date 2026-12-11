from django.test import SimpleTestCase

from src.apps.auto_api.models import ApiCaseDetailed, ApiCaseRelease, ApiInfo, ApiInfoRelease
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService as Service
from src.apps.auto_api.tests import test_case_publication_lifecycle as fixtures


class ApiInfoHistoryReferenceTests(SimpleTestCase):
    restore_connection = fixtures.ApiCasePublicationLifecycleTests.restore_connection
    setUp = fixtures.ApiCasePublicationLifecycleTests.setUp

    def bind(self, info, version, revision=None):
        return ApiCaseDetailed.objects.create(release=version, api_info=info,
                                              api_info_release=revision, case_sort=1)

    def test_history_lookup_excludes_draft_and_never_scans_json(self):
        info = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='接口')
        self.bind(info, self.draft)
        self.assertEqual(Service.find_api_info_history_references(info.id), [])
        self.bind(info, self.release)
        refs = Service.find_api_info_history_references(info.id)
        self.assertEqual([row['release_id'] for row in refs], [self.release.id])
        self.assertTrue(all('payload' not in row for row in refs))

    def test_history_lookup_filters_exact_interface_revision(self):
        info = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='接口')
        revisions = [ApiInfoRelease.objects.create(api_info=info, version_no=n, url='/example', status='deprecated')
                     for n in (1, 2)]
        for revision in revisions:
            self.bind(info, self.release, revision)
        refs = Service.find_api_info_history_references(info.id, api_info_release_id=revisions[1].id)
        self.assertEqual(len(refs), 1)
        self.assertEqual(refs[0]['api_info_release_id'], revisions[1].id)

    def test_interface_reference_past_previous_scan_batch_limit_is_not_missed(self):
        info = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='接口')
        ApiCaseDetailed.objects.bulk_create([ApiCaseDetailed(release=self.release, api_info=info, case_sort=n)
                                            for n in range(205)])
        self.assertEqual(len(Service.find_api_info_history_references(info.id)), 205)

    def test_interface_deletion_is_blocked_by_draft_or_historical_bindings(self):
        info = ApiInfo.objects.create(project_product=self.product, module=self.case.module, name='接口')
        self.assertTrue(Service.inspect_api_info_delete_dependencies(info.id)['can_delete'])
        step = self.bind(info, self.draft)
        self.assertFalse(Service.inspect_api_info_delete_dependencies(info.id)['can_delete'])
        step.delete()
        self.bind(info, self.release)
        self.assertFalse(Service.inspect_api_info_delete_dependencies(info.id)['can_delete'])

    def test_other_interface_bindings_do_not_block_this_interface(self):
        infos = [ApiInfo.objects.create(project_product=self.product, module=self.case.module, name=str(i))
                 for i in range(2)]
        self.bind(infos[1], self.release)
        self.assertEqual(Service.find_api_info_history_references(infos[0].id), [])
