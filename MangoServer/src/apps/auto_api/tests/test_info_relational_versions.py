"""真实 ORM 关系化接口版本回归：仅使用独立内存 SQLite，不运行迁移。"""
from copy import deepcopy

from django.db import connection
from django.test import SimpleTestCase
from django.test.utils import CaptureQueriesContext

from src.apps.auto_api import models
from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.services.api_info.mutation import ApiInfoMutationService as Mutation
from src.apps.auto_api.services.api_info.runtime import ApiInfoRuntimeService as Runtime
from src.apps.auto_api.services.api_info.version import ApiInfoVersionService as Versions
from src.apps.auto_api.api.serializers.api_info import ApiInfoListSerializersC, ApiInfoSummarySerializers
from src.apps.auto_api.tests import test_case_list_execution as fixtures


class InfoRelationalVersionsTests(SimpleTestCase):
    restore_connection = fixtures.CaseListExecutionQueryTests.restore_connection

    def setUp(self):
        fixtures.CaseListExecutionQueryTests.setUp(self)
        from src.apps.test_center.models import ProductModule
        ProductModule.objects.filter(pk=self.case.module_id).update(level=3)
        self.info = Mutation.create_definition({'name': '接口版本测试',
            'project_product': self.product.id, 'module': self.case.module_id,
            'url': '/items', 'protocol_type': 'http', 'method': 1, 'body_type': 'json',
            'headers': {'X-Version': 'original'}, 'body_config': {'source_type': 'value', 'body': {'value': 1}}},
            operator_id=self.case.case_people_id, record_config=False)

    def update(self, config):
        return Mutation.update_definition(self.info.id, config,
            operator_id=self.case.case_people_id, record_config=False)

    def published(self):
        draft = Versions.ensure_draft(self.info.id)
        return Versions.publish(self.info.id, draft.id, publisher_id=self.case.case_people_id)

    def test_models_do_not_store_whole_revision_json(self):
        self.assertFalse(hasattr(models, 'ApiInfoRevision'))
        self.assertFalse({'payload', 'checksum', 'revision'} & {f.name for f in models.ApiInfoRelease._meta.fields})
        self.assertFalse({'url', 'protocol_type', 'posterior_json_path'} & {f.name for f in models.ApiInfo._meta.fields})
        for model in (models.ApiInfoHttpConfig, models.ApiInfoWebSocketConfig, models.ApiInfoMcpConfig, models.ApiInfoGrpcConfig):
            self.assertEqual(model._meta.get_field('release').remote_field.model, models.ApiInfoRelease)
            self.assertNotIn('api_info', {f.name for f in model._meta.fields})

    def test_http_edit_changes_only_draft_not_published_version(self):
        published = self.published()
        self.update({'url': '/changed', 'headers': {}, 'body_config': {'source_type': 'value', 'body': {'value': 2}}})
        formal = Runtime.resolve_runtime(self.info.id, allow_draft=False, release_id=published.id)
        self.assertEqual(formal.url, '/items')
        self.assertEqual(formal.headers, {'X-Version': 'original'})
        self.assertEqual(formal.body_config['body'], {'value': 1})
        current = Runtime.resolve_runtime(self.info.id)
        self.assertEqual(current.url, '/changed')
        self.assertEqual(current.headers, {})
        self.assertTrue(Versions.get_publication_state(self.info.id).has_unpublished_changes)

    def test_republish_preserves_previous_config_and_only_one_current_version(self):
        first = self.published()
        self.update({'url': '/second'})
        second = self.published()
        first.refresh_from_db()
        self.assertEqual(first.status, 'deprecated')
        self.assertEqual((first.version_no, second.version_no), (1, 2))
        self.assertEqual(Runtime.resolve_runtime(self.info.id, release_id=first.id).url, '/items')
        self.assertEqual(self.info.versions.filter(status='published').count(), 1)
        self.assertEqual(self.info.versions.filter(status='draft').count(), 1)

    def test_freezing_and_publishing_preserve_distinct_version_actors(self):
        from src.apps.auto_api.api.serializers.api_info_version import ApiInfoVersionSerializer
        from src.apps.user.models import User

        creator = self.case.case_people
        editor = User.objects.create(name='编辑测试用户', username='version_editor', password='unused')
        publisher = User.objects.create(name='发布测试用户', username='version_publisher', password='unused')
        draft = Versions.ensure_draft(self.info.id)
        self.assertEqual(draft.created_by_id, creator.id)

        Mutation.update_definition(self.info.id, {'url': '/edited'}, operator_id=editor.id, record_config=False)
        draft.refresh_from_db()
        self.assertEqual((draft.created_by_id, draft.updated_by_id), (creator.id, editor.id))

        frozen = Versions.record_current(self.info.id, operator_id=creator.id)
        self.assertEqual(ApiInfoVersionSerializer(frozen).data['created_by_name'], creator.name)
        self.assertEqual(ApiInfoVersionSerializer(frozen).data['updated_by_name'], editor.name)
        self.assertIsNone(frozen.published_by_id)
        published = Versions.publish(self.info.id, frozen.id, publisher_id=publisher.id)
        self.assertEqual(published.id, frozen.id)
        self.assertEqual((published.created_by_id, published.updated_by_id, published.published_by_id),
                         (creator.id, editor.id, publisher.id))

    def test_checkout_copies_into_draft_and_does_not_modify_source(self):
        first = self.published()
        self.update({'url': '/changed'})
        Versions.checkout_to_editing(self.info.id, first.id, operator_id=self.case.case_people_id)
        self.assertEqual(Runtime.resolve_runtime(self.info.id).url, '/items')
        self.update({'url': '/restored-and-edited'})
        self.assertEqual(Runtime.resolve_runtime(self.info.id, release_id=first.id).url, '/items')

    def test_case_pins_existing_version_after_new_interface_publication(self):
        first = self.published()
        step = models.ApiCaseDetailed.objects.create(release=self.draft, api_info=self.info,
            api_info_release=first, case_sort=1)
        self.update({'url': '/second'})
        self.published()
        from src.apps.auto_api.services.api_case.step import ApiCaseStepService
        runtime = ApiCaseStepService.resolve_step_api_runtime(step)
        self.assertEqual(runtime.url, '/items')
        with self.assertRaises(AutoApiError):
            Versions.delete_version(self.info.id, first.id)

    def test_frozen_release_keeps_its_identity_and_existing_case_binding(self):
        from src.apps.auto_api.api.serializers.api_info_version import ApiInfoVersionSerializer
        from src.apps.auto_api.services.api_case.step import ApiCaseStepService
        from src.apps.auto_api.tests.info_version_fixtures import http_version
        from src.interfaces.mcp.tools.api.helpers import _api_info_release_delete_impact

        previously_published = self.published()
        frozen = http_version(self.info, status='frozen', configuration={'url': '/frozen'})
        step = models.ApiCaseDetailed.objects.create(release=self.draft, api_info=self.info,
                                                     api_info_release=frozen, case_sort=1)
        self.assertEqual(ApiInfoVersionSerializer(frozen).data['status'], 'frozen')
        self.assertEqual(ApiCaseStepService.resolve_step_api_runtime(step).url, '/frozen')
        before = _api_info_release_delete_impact(self.info.id, frozen.id)
        self.assertEqual(before['release']['status'], 'frozen')
        self.assertFalse(before['can_delete'])

        published = Versions.publish(self.info.id, frozen.id)
        self.assertEqual(published.id, frozen.id)
        self.assertEqual(published.status, 'published')
        previously_published.refresh_from_db()
        self.assertEqual(ApiInfoVersionSerializer(previously_published).data['status'], 'deprecated')
        step.refresh_from_db()
        self.assertEqual(step.api_info_release_id, frozen.id)
        self.assertEqual(ApiCaseStepService.resolve_step_api_runtime(step).url, '/frozen')

    def test_runtime_does_not_mutate_persistent_protocol_config(self):
        version = self.published()
        runtime = Runtime.resolve_runtime(self.info.id, release_id=version.id)
        runtime.headers['X-Version'] = 'temporary'
        self.assertEqual(Runtime.resolve_runtime(self.info.id, release_id=version.id).headers['X-Version'], 'original')

    def test_list_pagination_uses_bounded_eager_queries(self):
        self.published()
        queryset = ApiInfoListSerializersC.setup_eager_loading(models.ApiInfo.objects.all())
        with CaptureQueriesContext(connection) as queries:
            rows = ApiInfoListSerializersC(queryset, many=True).data
        self.assertEqual(rows[0]['url'], '/items')
        self.assertLessEqual(len(queries), 5)
        sql = str(ApiInfoSummarySerializers.setup_eager_loading(models.ApiInfo.objects.all()).query)
        self.assertNotIn('api_info_revision', sql)
        self.assertNotIn('binding_snapshot', sql)
        self.assertNotIn('body_config', sql)

    def test_case_version_configuration_batches_protocol_queries_without_loading_them_for_counts(self):
        from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
        from src.apps.auto_api.selectors.case_configuration import ApiCaseConfigurationSelector
        from src.apps.auto_api.tests.info_version_fixtures import http_version
        query_counts = []
        for total in (1, 12):
            for index in range(models.ApiCaseDetailed.objects.filter(release=self.draft).count(), total):
                info = models.ApiInfo.objects.create(project_product=self.product, module=self.case.module,
                    name=f'查询资源 {index}')
                formal = http_version(info, configuration={'url': f'/items/{index}'})
                models.ApiCaseDetailed.objects.create(release=self.draft, api_info=info,
                    api_info_release=formal, case_sort=index)
            with CaptureQueriesContext(connection) as queries:
                version = ApiCaseVersionSelector.versions().get(pk=self.draft.pk)
                config = ApiCaseVersionSelector.configuration(version)
            self.assertEqual(len(config['steps']), total)
            query_counts.append(len(queries))
            with CaptureQueriesContext(connection) as review_queries:
                version = ApiCaseVersionSelector.versions().get(pk=self.draft.pk)
                ApiCaseConfigurationSelector.configuration_content(version, interface_details=True)
            self.assertLessEqual(len(review_queries), 5)
        self.assertEqual(query_counts, [5, 5])
        with CaptureQueriesContext(connection) as count_queries:
            version = ApiCaseVersionSelector.versions().get(pk=self.draft.pk)
            ApiCaseVersionSelector.counts(version)
        self.assertFalse(any('FROM "api_info_http_config"' in item['sql'] for item in count_queries))

    def test_preloading_supports_shared_versions_and_all_protocol_families(self):
        from src.apps.auto_api.selectors.info_version import ApiInfoVersionSelector
        versions = []
        for protocol in ('http', 'sse', 'websocket', 'mcp', 'grpc'):
            version = models.ApiInfoRelease.objects.create(api_info=self.info, protocol_type=protocol, url='/items')
            if protocol in ('http', 'sse'):
                models.ApiInfoHttpConfig.objects.create(release=version, method=1)
            elif protocol == 'websocket':
                models.ApiInfoWebSocketConfig.objects.create(release=version)
            elif protocol == 'mcp':
                models.ApiInfoMcpConfig.objects.create(release=version, binding_snapshot={})
            else:
                models.ApiInfoGrpcConfig.objects.create(release=version, grpc_service_id=100, grpc_method_id=200,
                    full_method='/example.Service/Get', request_message='Request', response_message='Response')
            versions.extend([models.ApiInfoRelease.objects.get(pk=version.pk),
                models.ApiInfoRelease.objects.get(pk=version.pk)])
        with CaptureQueriesContext(connection) as queries:
            ApiInfoVersionSelector.preload_configuration([*versions, None])
            for version in versions:
                Runtime.version_configuration(version)
        self.assertEqual(len(queries), 4)

    def test_runtime_refuses_foreign_version_and_draft_for_fixed_execution(self):
        draft = Versions.ensure_draft(self.info.id)
        with self.assertRaises(AutoApiError):
            Runtime.resolve_runtime(self.info.id, allow_draft=False, release_id=draft.id)
        with self.assertRaises(AutoApiError):
            Runtime.resolve_runtime(self.info.id + 1, release_id=draft.id)

    def test_unpublished_version_with_execution_evidence_cannot_be_deleted(self):
        from src.apps.test_center.models import ExecutionResult
        version = Versions.record_current(self.info.id)
        ExecutionResult.objects.create(target_type='api_info', target_id=self.info.id,
            source_type='mcp', release_id=version.id, status=1)
        with self.assertRaisesMessage(AutoApiError, '已有执行记录'):
            Versions.delete_version(self.info.id, version.id)
        self.assertTrue(models.ApiInfoRelease.objects.filter(pk=version.id).exists())

    def test_history_version_with_migrated_execution_evidence_cannot_be_deleted(self):
        from src.apps.test_center.models import ExecutionResult

        version = self.published()
        self.update({'url': '/second'})
        self.published()
        ExecutionResult.objects.create(target_type='api_info', target_id=self.info.id, source_type='mcp',
            source_snapshot={'legacy_api_version': {'release_id': version.id}}, status=1)
        with self.assertRaisesMessage(AutoApiError, '已有执行记录'):
            Versions.delete_version(self.info.id, version.id)

    def test_published_evaluation_choice_uses_frozen_protocol_not_draft_protocol(self):
        from src.apps.evaluation.selectors.target import published_interfaces
        version = self.published()
        models.ApiInfoRelease.objects.filter(api_info=self.info, status='draft').update(protocol_type='websocket')
        target = published_interfaces(self.product.id).get(pk=self.info.id)
        self.assertEqual(target.protocol_type, 'http')
        self.assertEqual(target.published_release_id, version.id)

    def test_sse_and_websocket_configs_are_copied_per_version(self):
        for protocol in ('sse', 'websocket'):
            with self.subTest(protocol=protocol):
                self.update({'protocol_type': protocol, 'url': '/stream',
                    'headers': {'X-Stream': 'frozen'}, 'body_config': {'messages': ['hello']}})
                formal = self.published()
                self.update({'headers': {'X-Stream': 'edited'}})
                self.assertEqual(Runtime.version_configuration(formal)['headers'], {'X-Stream': 'frozen'})
                Versions.checkout_to_editing(self.info.id, formal.id)
                self.assertEqual(Runtime.current_payload(models.ApiInfo.objects.get(pk=self.info.id))['headers'],
                    {'X-Stream': 'frozen'})

    def test_grpc_freezes_descriptor_identity_schema_and_call_parameters(self):
        draft = Versions.ensure_draft(self.info.id)
        models.ApiInfoRelease.objects.filter(pk=draft.pk).update(protocol_type='grpc', url='grpc://example.com')
        models.ApiInfoGrpcConfig.objects.create(release=draft, grpc_service_id=100, grpc_method_id=200,
            descriptor_file_id=300, service_name='Resource', full_method='/sample.Resource/Get',
            request_message='GetRequest', response_message='GetResponse',
            request_json_schema={'type': 'object'}, grpc_config={'body_config': {'body': {'id': 1}}})
        formal = self.published()
        models.ApiInfoGrpcConfig.objects.filter(release=draft).update(full_method='/sample.Resource/Changed',
            descriptor_file_id=301, grpc_config={'body_config': {'body': {'id': 2}}})
        config = Runtime.version_configuration(models.ApiInfoRelease.objects.get(pk=formal.pk))
        self.assertEqual(config['grpc_binding']['full_method'], '/sample.Resource/Get')
        self.assertEqual(config['grpc_binding']['descriptor_file_id'], 300)
        self.assertEqual(config['body_config']['body'], {'id': 1})
