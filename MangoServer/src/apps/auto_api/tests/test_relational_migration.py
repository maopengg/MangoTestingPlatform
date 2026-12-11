"""Historical-model and migration-operation tests using isolated fixtures."""
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.apps import apps
from django.db import connections
from django.db.backends.sqlite3.base import DatabaseWrapper
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.state import ProjectState
from django.test import SimpleTestCase, override_settings

from scripts.maintenance.api_version_upgrade.convert import CaseConversion as Conversion, require_backup
from scripts.maintenance.api_version_upgrade.info import InfoConversion
from scripts.maintenance.api_version_upgrade.baseline import BASELINE
from scripts.maintenance.api_version_upgrade.payload import (checksum, remap_configuration, remap_counting,
    remap_result, revision_payload, validate_configuration_step_references)
from scripts.maintenance.api_version_upgrade.plan import expanded_state, expansion_operations, target_state


def old_payload(case_id=1):
    return {'api_case': {'id': case_id, 'front_custom': [{'key': 'value', 'value': 'unchanged'}]},
        'api_case_detailed': [{'id': 10, 'case': case_id, 'logical_id': 'step-10', 'api_info_id': 1,
            'api_info_revision_id': 1, 'case_sort': 1,
            'api_case_detailed_parameter': [{'id': 11, 'case_detailed': 10, 'name': '业务验证',
                'headers': [], 'is_test_point': None, 'ass_json_all': {'ok': True}}]}],
        'runtime': {}, 'dependencies': {'data_factory_configs': []}}


class UnifiedMigrationGraphTests(SimpleTestCase):
    def test_contract_is_gated_and_old_revision_columns_are_not_dropped_individually(self):
        from django.db import migrations
        loader = MigrationLoader(None, ignore_no_migrations=True)
        nodes = {key: item for key, item in loader.graph.nodes.items() if 'api_versions_' in item.name}
        self.assertLessEqual(len(nodes), 12)
        verify = next(key for key in nodes if key[1].endswith('api_versions_verify'))
        for key, item in nodes.items():
            if key[1].endswith('api_versions_contract'):
                self.assertIn(verify, loader.graph.forwards_plan(key))
            for operation in item.operations:
                if isinstance(operation, migrations.RemoveField):
                    self.assertNotIn(operation.model_name, ('apiinforevision', 'apicaserevision'))
        final = loader.project_state()
        self.assertNotIn(('auto_api', 'apiinforevision'), final.models)
        self.assertNotIn(('auto_api', 'apicaserevision'), final.models)
        self.assertFalse(final.models['auto_api', 'apicasedetailed'].fields['release'].null)
        for name in ('apiinfohttpconfig', 'apiinfomcpconfig', 'apiinfogrpcconfig', 'apiinfowebsocketconfig'):
            self.assertFalse(final.models['auto_api', name].fields['release'].null)
            self.assertNotIn('api_info', final.models['auto_api', name].fields)


class ActorFieldMigrationTests(SimpleTestCase):
    def setUp(self):
        loader = MigrationLoader(None, ignore_no_migrations=True)
        key = ('auto_api', '0063_api_info_version_actors')
        self.migration = loader.graph.nodes[key]
        self.before = loader.project_state(key, at_end=False)
        self.memory = DatabaseWrapper({'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:',
            'TIME_ZONE': None, 'CONN_HEALTH_CHECKS': False, 'CONN_MAX_AGE': 0, 'OPTIONS': {},
            'AUTOCOMMIT': True}, alias='actor-migration-memory')
        connections[self.memory.alias] = self.memory
        self.addCleanup(connections.__delitem__, self.memory.alias)
        self.addCleanup(self.memory.close)
        historical = self.before.apps
        tables = [('auto_user', 'User'), ('auto_user', 'Role'), ('test_center', 'Project'),
                  ('test_center', 'ProjectProduct'),
                  ('test_center', 'ProductModule'), ('auto_api', 'ApiInfo'), ('auto_api', 'ApiInfoRelease')]
        with self.memory.schema_editor() as editor:
            for app, name in tables:
                editor.create_model(historical.get_model(app, name))
        def rows(app, name):
            return historical.get_model(app, name).objects.using(self.memory.alias)

        rows('auto_user', 'User').create(id=1, name='User', username='fixture', password='not-a-secret')
        rows('test_center', 'Project').create(id=1, name='Project')
        rows('test_center', 'ProjectProduct').create(id=1, name='Product', project_id=1)
        rows('test_center', 'ProductModule').create(id=1, name='Module', project_product_id=1)
        rows('auto_api', 'ApiInfo').create(id=1, name='API', project_product_id=1, module_id=1)
        rows('auto_api', 'ApiInfoRelease').create(id=101, api_info_id=1, url='/example')

    def test_resumes_after_first_column_committed(self):
        first_column = self.before.clone()
        first_operation = self.migration.operations[0]
        first_operation.state_forwards('auto_api', first_column)
        with self.memory.schema_editor() as editor:
            first_operation.database_forwards('auto_api', editor, self.before, first_column)
        first_column.apps.get_model('auto_api', 'ApiInfoRelease').objects.using(self.memory.alias).filter(
            pk=101).update(created_by_id=1)

        for _ in range(2):
            with self.memory.schema_editor() as editor:
                state = self.migration.apply(self.before.clone(), editor)
        release = state.apps.get_model('auto_api', 'ApiInfoRelease').objects.using(self.memory.alias).get(pk=101)
        self.assertEqual(release.created_by_id, 1)
        self.assertIsNone(release.updated_by_id)

    def test_rejects_existing_column_without_user_foreign_key(self):
        with self.memory.cursor() as cursor:
            cursor.execute('ALTER TABLE api_info_release ADD COLUMN created_by_id BIGINT NULL')

        with self.assertRaisesMessage(RuntimeError, 'created_by_id 已存在，但不是预期的可空用户外键'):
            with self.memory.schema_editor() as editor:
                self.migration.apply(self.before.clone(), editor)
        with self.memory.cursor() as cursor:
            columns = self.memory.introspection.get_table_description(cursor, 'api_info_release')
        self.assertNotIn('updated_by_id', {column.name for column in columns})


class MigrationPayloadTests(SimpleTestCase):
    def test_nested_resource_version_updates_are_remapped_without_rewriting_business_values(self):
        original = {'callback_checks': [{'trigger_step_key': 'step-10'}],
            'resource_cleanup': [{'trigger_step_key': 'step-10', 'api_info_id': 7,
                'version_updates': [{'trigger_step_key': 'step-20', 'api_info_id': 8,
                    'response_id_path': 'data.id', 'success_response': {'business_note': 'step-20'}}]}],
            'case_flow': 'step-10 -> step-20'}
        copied = remap_configuration(original, {'10': 100, '20': 200})
        self.assertEqual(copied['resource_cleanup'][0]['version_updates'][0]['trigger_step_key'], 'step-200')
        self.assertEqual(copied['resource_cleanup'][0]['version_updates'][0]['success_response'], {'business_note': 'step-20'})
        self.assertEqual(original['resource_cleanup'][0]['version_updates'][0]['trigger_step_key'], 'step-20')
        validate_configuration_step_references(copied, [{'id': 100, 'api_info_id': 7}, {'id': 200, 'api_info_id': 8}])
        copied['resource_cleanup'][0]['version_updates'][0]['trigger_step_key'] = 'step-20'
        with self.assertRaises(RuntimeError):
            validate_configuration_step_references(copied, [{'id': 100, 'api_info_id': 7}, {'id': 200, 'api_info_id': 8}])

    def test_unknown_nested_step_and_cross_interface_reference_are_rejected(self):
        value = {'callback_checks': [], 'resource_cleanup': [{'trigger_step_key': 'step-10',
            'version_updates': [{'trigger_step_key': 'step-99', 'api_info_id': 8}]}], 'case_flow': None}
        with self.assertRaises(RuntimeError):
            remap_configuration(value, {'10': 100})
        value['resource_cleanup'][0]['version_updates'][0]['trigger_step_key'] = 'step-10'
        with self.assertRaises(RuntimeError):
            validate_configuration_step_references(value, [{'id': 10, 'api_info_id': 7}])

    def test_frozen_headers_do_not_reuse_collation_equivalent_credentials(self):
        from scripts.maintenance.api_version_upgrade.headers import FrozenHeaders
        for stored in (SimpleNamespace(pk=10,key='x-fixture',value='AbC'),
                       SimpleNamespace(pk=10,key='X-Fixture',value='abc'),
                       SimpleNamespace(pk=10,key='X-Fixture',value='AbC ')):
            with self.subTest(key=stored.key,value=stored.value):
                manager=Mock()
                exact=SimpleNamespace(pk=11,key='X-Fixture',value='AbC')
                manager.filter.return_value.order_by.return_value=[stored,exact]
                helper=FrozenHeaders.__new__(FrozenHeaders)
                helper.rows=manager
                helper.resolve=Mock(return_value={})
                self.assertEqual(helper.normalize(1,[],{'X-Fixture':'AbC'}),[11])
                manager.create.assert_not_called()
                manager.filter.return_value.order_by.return_value=[stored]
                manager.create.return_value=exact
                self.assertEqual(helper.normalize(1,[],{'X-Fixture':'AbC'}),[11])
                manager.create.assert_called_once_with(project_product_id=1,key='X-Fixture',value='AbC',status=0)

    def test_checksum_owner_and_schema_are_required(self):
        payload = old_payload()
        revision = SimpleNamespace(pk=1, api_case_id=1, snapshot_schema_version=2, payload=payload,
                                   checksum=checksum(payload))
        self.assertEqual(revision_payload(revision), payload)
        for field, bad in (('checksum', 'invalid'), ('api_case_id', 2), ('snapshot_schema_version', 1)):
            original = getattr(revision, field)
            setattr(revision, field, bad)
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                revision_payload(revision)
            setattr(revision, field, original)

    def test_result_remapping_leaves_business_ids_and_counts_unchanged(self):
        original = {'status': 1, 'steps': [{'id': 10, 'parameter_id': 11,
            'response': {'json': {'id': 10, 'parameter_id': 11}},
            'execution_context': {'case_detailed_id': 10, 'snapshot_id': 'unchanged'}}]}
        value = remap_result(original, 5, {'10': 100}, {'11': 101})
        self.assertEqual((value['steps'][0]['id'], value['steps'][0]['parameter_id']), (100, 101))
        self.assertEqual(value['steps'][0]['response'], original['steps'][0]['response'])
        self.assertEqual(original['steps'][0]['id'], 10)
        self.assertEqual(value['case_release_id'], 5)
        summary = {'meta': {'api_test_point_ids': [11], 'api_test_point_count': 1, 'api_count_by_scenario': False}}
        mapped = remap_counting(summary, {'11': 101})
        self.assertEqual(mapped['meta']['api_test_point_ids'], [101])
        self.assertEqual(mapped['meta']['api_test_point_count'], 1)
        self.assertIs(mapped['meta']['api_count_by_scenario'], False)

    def test_unknown_evidence_and_trigger_identity_are_not_guessed(self):
        with self.assertRaises(RuntimeError):
            remap_result({'steps': [{'id': 99}]}, 5, {'10': 100}, {})
        with self.assertRaises(RuntimeError):
            remap_configuration({'callback_checks': [{'trigger_step_key': 'step-99'}],
                                 'resource_cleanup': [], 'case_flow': None}, {'10': 100})

    def test_write_guard_rejects_test_and_missing_pause_confirmation(self):
        for database in ('test_mango_platform_fixture', 'dev_mango_platform_fixture'):
            with patch.dict('os.environ', {}, clear=True), self.assertRaises(RuntimeError):
                require_backup(SimpleNamespace(settings_dict={'NAME': database}))

    def test_empty_install_does_not_require_a_dev_business_backup(self):
        from scripts.maintenance.api_version_upgrade.convert import convert, verify_before_contract
        with patch('scripts.maintenance.api_version_upgrade.convert.has_source_data', return_value=False), patch(
                'scripts.maintenance.api_version_upgrade.convert.require_backup') as backup:
            convert(object(), SimpleNamespace(connection=object()))
            verify_before_contract(object(), SimpleNamespace(connection=object()))
        backup.assert_not_called()


class HistoricalConversionTests(SimpleTestCase):
    def setUp(self):
        loader = MigrationLoader(None, ignore_no_migrations=True)
        before = loader.project_state(BASELINE)
        target = target_state(before, ProjectState.from_apps(apps))
        self.historical = expanded_state(before, target).apps
        self.original = connections['default']
        self.memory = DatabaseWrapper({'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:',
            'TIME_ZONE': None, 'CONN_HEALTH_CHECKS': False, 'CONN_MAX_AGE': 0, 'OPTIONS': {},
            'AUTOCOMMIT': True}, alias='relational-migration-memory')
        connections['relational-migration-memory'] = self.memory
        self.addCleanup(self.restore)
        selected = {
            'auto_user': ('User',), 'test_center': ('Project', 'ProjectProduct', 'ProductModule',
                'TestSuiteDetails', 'ExecutionResult'),
            'auto_api': ('ApiCase', 'ApiCaseRevision', 'ApiCaseRelease', 'ApiCaseDetailed',
                'ApiCaseDetailedParameter', 'ApiHeaders', 'ApiInfo', 'ApiInfoRevision', 'ApiCaseExecutionTrace',
                'ApiCaseExecutionStep', 'ModuleCoverageCase', 'ModuleCoverageCaseSnapshot', 'ApiInfoRelease',
                'ApiInfoHttpConfig', 'ApiInfoMcpConfig', 'ApiInfoGrpcConfig', 'ApiInfoWebSocketConfig',
                'GrpcServiceDefinition', 'GrpcMethodDefinition'),
            'auto_data_factory': ('DataFactoryCaseConfig','DataFactoryTemplate'), 'task_center': ('TasksDetails',),
            'auto_perf': ('PerfScenario',), 'evaluation': ('EvaluationCase', 'EvaluationDatasetItem', 'EvaluationDatasetVersion'),
        }
        with self.memory.schema_editor() as editor:
            for app, names in selected.items():
                for name in names:
                    editor.create_model(self.historical.get_model(app, name))
        self.memory.disable_constraint_checking()
        connections['default'] = self.memory
        self.get = lambda app, name: self.historical.get_model(app, name).objects
        self.get('test_center', 'Project').create(id=1, name='Project')
        self.get('test_center', 'ProjectProduct').create(id=1, name='Product', project_id=1)
        self.get('test_center', 'ProductModule').create(id=1, name='Module', project_product_id=1)
        self.get('auto_user', 'User').create(id=1, name='User', username='fixture', password='not-a-secret')
        self.case = self.get('auto_api', 'ApiCase').create(id=1, name='Case', project_product_id=1,
            module_id=1, case_people_id=1, front_custom=[{'key': 'draft', 'value': 'original'}])
        self.get('auto_api', 'ApiInfo').create(id=1, name='API', project_product_id=1, module_id=1)
        self.get('auto_api', 'ApiInfoHttpConfig').create(api_info_id=1, method=0, url='/editing')
        self.info_revision = self.get('auto_api', 'ApiInfoRevision').create(id=1, api_info_id=1,
            revision_no=1, payload={'api_info': {'method': 0, 'url': '/items'}},
            checksum=checksum({'api_info': {'method': 0, 'url': '/items'}}))
        self.get('auto_api', 'ApiInfoRelease').create(id=101, api_info_id=1, revision_id=1,
            version_no=1, version_label='V1', is_current=True)
        self.step = self.get('auto_api', 'ApiCaseDetailed').create(id=10, case_id=1, api_info_id=1,
            pinned_api_info_revision_id=1, case_sort=1)
        self.scene = self.get('auto_api', 'ApiCaseDetailedParameter').create(id=11, case_detailed_id=10,
            name='Draft scene', is_test_point=False)
        payload = old_payload()
        self.revision = self.get('auto_api', 'ApiCaseRevision').create(id=1, api_case_id=1, revision_no=1,
            payload=payload, checksum=checksum(payload))
        self.release = self.get('auto_api', 'ApiCaseRelease').create(id=77, api_case_id=1, revision_id=1,
            version_no=1, version_label='V1', is_current=True)
        self.runner = Conversion(self.historical, self.memory, 'backup-fixture')

    def restore(self):
        connections['default'] = self.original
        del connections['relational-migration-memory']
        self.memory.close()

    def convert(self):
        info = InfoConversion(self.historical, self.memory, 'backup-fixture')
        info.preflight()
        self.runner.preflight()
        info.convert()
        self.runner.convert_configurations()
        self.runner.convert_bindings()
        self.runner.convert_evidence()
        info.convert_references()
        info.verify()
        self.runner.verify()
        self.runner.discard_history()
        info.discard_history()

    def add_history(self):
        payload = old_payload()
        payload['api_case_detailed'][0]['id'] = 20
        payload['api_case_detailed'][0]['logical_id'] = 'step-20'
        scene = payload['api_case_detailed'][0]['api_case_detailed_parameter'][0]
        scene.update(id=21, case_detailed=20)
        config = {'id': 300, 'source_type': 3, 'source_id': 21, 'template': 150,
                  'stage': 1, 'sort': 0, 'status': 1, 'field_overrides': {}, 'cleanup_strategy': None, 'name': None}
        payload['dependencies']['data_factory_configs'] = [config]
        revision = self.get('auto_api', 'ApiCaseRevision').create(id=2, api_case_id=1, revision_no=2,
            payload=payload, checksum=checksum(payload))
        version = self.get('auto_api', 'ApiCaseRelease').create(id=78, api_case_id=1, revision_id=2,
            version_no=2, version_label='V2', is_current=False)
        binding = self.get('auto_data_factory', 'DataFactoryCaseConfig').create(id=300,
            source_type=3, source_id=21, template_id=150, status=1, cleanup_strategy=None)
        return revision, version, binding

    def test_only_current_states_are_copied_and_proven_orphan_is_removed(self):
        revision, version, binding = self.add_history()
        self.convert()
        self.assertFalse(self.runner.versions.filter(pk=version.pk).exists())
        self.assertFalse(self.runner.factories.filter(pk=binding.pk).exists())
        revision.refresh_from_db()
        self.assertIsNone(revision.migration_release_id)
        self.assertEqual(set(self.runner.versions.values_list('status', flat=True)), {'draft', 'published'})
        self.assertEqual(self.runner.steps.count(), 2)
        self.assertEqual(self.runner.info.versions.count(), 2)
        self.convert()

    def test_prepublished_and_published_are_both_retained(self):
        payload = old_payload()
        revision = self.get('auto_api', 'ApiCaseRevision').create(api_case_id=1, revision_no=3,
            payload=payload, checksum=checksum(payload))
        version = self.get('auto_api', 'ApiCaseRelease').create(api_case_id=1, revision_id=revision.pk,
            version_no=3, version_label='V3', status='prepublished', is_current=False)
        self.convert()
        version.refresh_from_db()
        self.assertIsNone(version.version_no)
        self.assertEqual(set(self.runner.versions.values_list('status', flat=True)), {'draft', 'prepublished', 'published'})

    def test_unknown_orphan_still_blocks_without_deleting(self):
        config = self.get('auto_data_factory', 'DataFactoryCaseConfig').create(source_type=3,
            source_id=999, template_id=150)
        with self.assertRaisesMessage(RuntimeError, '无法从历史快照核对'):
            self.runner.preflight()
        self.assertTrue(self.runner.factories.filter(pk=config.pk).exists())

    def test_large_json_revision_scans_use_primary_key_instead_of_revision_sort(self):
        from scripts.maintenance.api_version_upgrade.scope import selected_revisions
        selected = selected_revisions(self.runner.revisions, self.runner.versions)
        self.assertEqual(selected.query.order_by, ('pk',))

    def test_old_task_binding_keeps_exact_original_release(self):
        revision, version, binding = self.add_history()
        task = self.get('task_center', 'TasksDetails').create(task_id=1, type=1, api_case_id=1,
            api_case_revision_id=revision.pk, api_case_release_id=version.pk)
        self.runner.factories.filter(pk=binding.pk).delete()
        self.convert()
        task.refresh_from_db()
        version.refresh_from_db()
        self.assertEqual(task.api_case_release_id,version.pk)
        self.assertEqual(version.status,'archived')

    def test_case_status_migrations_keep_numbered_history_and_existing_references(self):
        revision, historical, binding = self.add_history()
        task = self.get('task_center', 'TasksDetails').create(task_id=1, type=1, api_case_id=1,
            api_case_revision_id=revision.pk, api_case_release_id=historical.pk)
        binding.delete()
        self.convert()
        releases = self.get('auto_api', 'ApiCaseRelease')
        frozen = releases.create(api_case_id=self.case.pk, revision_id=revision.pk,
                                 status='archived', is_current=False)
        retired = releases.create(api_case_id=self.case.pk, revision_id=revision.pk,
                                  status='retired', version_no=3, is_current=False)
        result = self.get('test_center', 'ExecutionResult').create(source_type='report', target_type='api_case',
            target_id=self.case.pk, test_env=0, status=1, release_id=historical.pk, result_data={'status': 1})
        schema_editor = SimpleNamespace(connection=self.memory)
        unify = import_module('src.apps.auto_api.migrations.0062_unify_version_statuses').unify_version_statuses
        repair = import_module('src.apps.auto_api.migrations.0064_repair_case_history_status').repair_case_history_status

        for operation in (unify, repair):
            with self.subTest(operation=operation.__name__):
                if operation is repair:
                    # Reproduce the status left by the original 0062 on an already migrated database.
                    releases.filter(pk=historical.pk).update(status='frozen')
                operation(self.historical, schema_editor)
                operation(self.historical, schema_editor)
                for row, expected in ((historical, 'deprecated'), (frozen, 'frozen'),
                                      (retired, 'retired'), (self.release, 'published')):
                    row.refresh_from_db()
                    self.assertEqual(row.status, expected)
                task.refresh_from_db()
                result.refresh_from_db()
                self.assertEqual(historical.version_no, 2)
                self.assertEqual(task.api_case_release_id, historical.pk)
                self.assertEqual(result.release_id, historical.pk)
                self.assertEqual(result.result_data, {'status': 1})

    def test_required_revision_without_release_gets_exact_configuration_not_current(self):
        payload=old_payload()
        payload['api_case']['front_custom']=[{'key':'source','value':'old-required'}]
        revision=self.get('auto_api','ApiCaseRevision').create(api_case_id=1,revision_no=2,
            payload=payload,checksum=checksum(payload))
        task=self.get('task_center','TasksDetails').create(task_id=1,type=1,api_case_id=1,api_case_revision_id=revision.pk)
        self.convert()
        task.refresh_from_db()
        version=self.runner.versions.get(pk=task.api_case_release_id)
        self.assertEqual(version.revision_id,revision.pk)
        self.assertEqual(version.front_custom,payload['api_case']['front_custom'])
        self.assertEqual(version.status,'archived')
        self.convert()

    def test_frozen_header_values_are_restored_without_mutating_live_header(self):
        header=self.get('auto_api','ApiHeaders').create(project_product_id=1,key='X-Fixture',value='now',status=1)
        payload=old_payload()
        payload['api_case']['front_headers']=[header.pk]
        payload['runtime']['resolved_front_headers']={'X-Fixture':'then'}
        scene=payload['api_case_detailed'][0]['api_case_detailed_parameter'][0]
        scene.update(headers=[header.pk],resolved_headers={'X-Fixture':'scenario-then'})
        self.runner.revisions.filter(pk=1).update(payload=payload,checksum=checksum(payload))
        self.convert()
        self.release.refresh_from_db()
        header.refresh_from_db()
        frozen=self.runner.scenes.get(case_detailed__release_id=77)
        self.assertEqual(header.value,'now')
        self.assertEqual(self.runner.headers.resolve(1,self.release.front_headers),{'X-Fixture':'then'})
        self.assertEqual(self.runner.headers.resolve(1,frozen.headers),{'X-Fixture':'scenario-then'})

    def test_empty_frozen_headers_do_not_inherit_new_defaults(self):
        self.get('auto_api','ApiHeaders').create(project_product_id=1,key='X-New-Default',value='new',status=1)
        payload=old_payload()
        payload['runtime']['resolved_front_headers']={}
        self.runner.revisions.filter(pk=1).update(payload=payload,checksum=checksum(payload))
        self.convert()
        from src.apps.auto_api.services.api_case.runtime import ApiCaseRuntimeService
        aggregate=ApiCaseRuntimeService.load(77)
        self.assertEqual(aggregate.api_case._revision_front_headers,{})
        self.assertTrue(aggregate.steps[0].execution_config['case_headers_empty'])

    @override_settings(STORAGES={'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'}})
    def test_old_report_and_file_evidence_survive_without_loading_or_rewriting_file(self):
        revision, version, _ = self.add_history()
        summary = {'meta': {'api_test_point_ids': [21], 'api_test_point_count': 1}}
        detail = self.get('test_center', 'TestSuiteDetails').create(test_suite_id=1, type=1,
            project_product_id=1, test_env=0, case_id=1, status=1, retry=0, case_sum=1, success=1,
            api_case_revision_id=revision.pk, api_case_release_id=version.pk, summary_data=summary)
        result = self.get('test_center', 'ExecutionResult').create(source_type='report', target_type='api_case',
            target_id=1, test_env=0, status=1, revision_id=revision.pk, release_id=version.pk,
            result_object_key='old-evidence.json.gz', result_size=123, result_checksum='unchanged')
        trace = self.get('auto_api', 'ApiCaseExecutionTrace').create(trace_id='legacy-trace', case_id=1,
            source_type=4, status=1, summary={'case_revision_id': revision.pk,
                'case_release_id': version.pk, 'execution_source': 'editing'})
        with patch('scripts.maintenance.api_version_upgrade.convert.default_storage.open') as read:
            self.convert()
            read.assert_not_called()
        detail.refresh_from_db()
        result.refresh_from_db()
        self.assertIsNone(detail.api_case_release_id)
        self.assertIsNone(detail.api_case_revision_id)
        self.assertEqual(detail.summary_data['meta'], summary['meta'])
        self.assertEqual((detail.case_sum, detail.success, detail.status), (1, 1, 1))
        self.assertEqual(result.result_object_key, 'old-evidence.json.gz')
        self.assertEqual((result.result_size, result.result_checksum), (123, 'unchanged'))
        self.assertEqual(result.source_snapshot['legacy_api_version']['release_id'], version.pk)
        trace.refresh_from_db()
        self.assertNotIn('case_release_id', trace.summary)
        self.assertEqual(trace.summary['legacy_api_version']['revision_id'], revision.pk)
        self.convert()

    def test_old_interface_dependency_is_not_silently_upgraded(self):
        payload = {'api_info': {'method': 1, 'url': '/old-write'}}
        old = self.get('auto_api', 'ApiInfoRevision').create(api_info_id=1, revision_no=2,
            payload=payload, checksum=checksum(payload))
        self.runner.steps.filter(pk=10).update(pinned_api_info_revision_id=old.pk)
        self.convert()
        self.step.refresh_from_db()
        version = self.runner.info.versions.get(pk=self.step.api_info_release_id)
        self.assertEqual(version.url,'/old-write')
        self.assertEqual(version.revision_id,old.pk)
        self.assertEqual(version.status,'archived')

    def test_history_only_interface_revision_is_not_converted_and_result_is_retained(self):
        payload = {'api_info': {'method': 1, 'url': '/old-write'}}
        old = self.get('auto_api', 'ApiInfoRevision').create(api_info_id=1, revision_no=2,
            payload=payload, checksum=checksum(payload))
        release = self.get('auto_api', 'ApiInfoRelease').create(api_info_id=1, revision_id=old.pk,
            version_no=2, version_label='V2', is_current=False)
        body = {'response': {'id': 77}}
        result = self.get('test_center', 'ExecutionResult').create(source_type='mcp', target_type='api_info',
            target_id=1, revision_id=old.pk, release_id=release.pk, status=1, result_data=body)
        self.convert()
        result.refresh_from_db()
        old.refresh_from_db()
        self.assertIsNone(old.migration_release_id)
        self.assertIsNone(result.release_id)
        self.assertEqual(result.result_data, body)
        self.assertEqual(result.source_snapshot['legacy_api_version']['release_id'], release.pk)
        self.assertFalse(self.runner.info.versions.filter(pk=release.pk).exists())
        self.convert()

    def test_identical_old_interface_dependency_reuses_retained_configuration(self):
        old = self.get('auto_api', 'ApiInfoRevision').create(api_info_id=1, revision_no=2,
            payload=self.info_revision.payload, checksum=self.info_revision.checksum)
        self.runner.steps.filter(pk=10).update(pinned_api_info_revision_id=old.pk)
        self.convert()
        self.step.refresh_from_db()
        self.assertEqual(self.runner.info.versions.get(pk=self.step.api_info_release_id).revision_id,old.pk)
        self.assertEqual(self.runner.info.versions.count(), 3)

    def test_old_evaluation_dependency_is_preserved(self):
        old = self.get('auto_api', 'ApiInfoRevision').create(api_info_id=1, revision_no=2,
            payload=self.info_revision.payload, checksum=self.info_revision.checksum)
        evaluation = self.get('evaluation', 'EvaluationCase').create(name='Legacy evaluation', project_product_id=1,
            config={'target': {'binding': {'type': 'api_info', 'ref_id': 1,
                'version_ref': {'kind': 'api_info_revision', 'id': old.pk}}}})
        self.convert()
        evaluation.refresh_from_db()
        ref = evaluation.config['target']['binding']['version_ref']
        self.assertEqual(self.runner.info.versions.get(pk=ref['id']).revision_id,old.pk)

    def test_old_scope_checkpoint_cannot_be_resumed(self):
        self.runner.versions.filter(pk=77).update(migration_mapping={'backup': 'backup-fixture', 'source': 'old'})
        with self.assertRaisesMessage(RuntimeError, '范围不一致'):
            self.runner.preflight()

    def test_multiple_prepublished_candidates_are_not_guessed(self):
        for number in (2, 3):
            self.get('auto_api', 'ApiCaseRelease').create(api_case_id=1, revision_id=1,
                version_no=number, version_label=f'V{number}', status='prepublished', is_current=False)
        with self.assertRaisesMessage(RuntimeError, '当前版本状态不唯一'):
            self.runner.preflight()

    def test_orphan_used_by_current_version_is_not_deleted(self):
        revision, version, binding = self.add_history()
        self.runner.versions.filter(pk=77).update(is_current=False)
        self.runner.versions.filter(pk=version.pk).update(is_current=True)
        with self.assertRaisesMessage(RuntimeError, '当前版本仍依赖孤立'):
            self.runner.preflight()
        self.assertTrue(self.runner.factories.filter(pk=binding.pk).exists())

    def test_changed_orphan_is_not_deleted(self):
        _, _, binding = self.add_history()
        self.runner.factories.filter(pk=binding.pk).update(field_overrides={'changed': True})
        with self.assertRaisesMessage(RuntimeError, '与历史快照不一致'):
            self.runner.preflight()
        self.assertTrue(self.runner.factories.filter(pk=binding.pk).exists())

    def test_discarded_corrupt_history_does_not_block_current_configuration(self):
        self.get('auto_api', 'ApiCaseRevision').create(api_case_id=1, revision_no=2,
            payload={'obsolete': True}, checksum='old-invalid')
        self.get('auto_api', 'ApiInfoRevision').create(api_info_id=1, revision_no=2,
            payload={'obsolete': True}, checksum='old-invalid')
        self.convert()
        self.assertEqual(self.runner.versions.count(), 2)
        self.assertEqual(self.runner.info.versions.count(), 2)

    def test_five_protocols_keep_draft_and_current_release_without_archived_copies(self):
        from copy import deepcopy
        service = self.get('auto_api', 'GrpcServiceDefinition').create(name='Fixture service',
            service_name='Fixture', descriptor_file_id=1)
        method = self.get('auto_api', 'GrpcMethodDefinition').create(service_id=service.pk, name='Get',
            full_method='/example.Fixture/Get', request_message='Request', response_message='Response')
        for number, protocol in enumerate(('sse', 'websocket', 'mcp', 'grpc'), 2):
            self.get('auto_api', 'ApiInfo').create(id=number, name=protocol, project_product_id=1,
                module_id=1, protocol_type=protocol, url='/editing')
            config = {'protocol_type': protocol, 'url': '/frozen', 'method': 0}
            if protocol == 'mcp':
                binding = {'tool_name': 'echo', 'server_url': 'https://example.com/mcp'}
                self.get('auto_api', 'ApiInfoMcpConfig').create(api_info_id=number,
                    binding_snapshot=binding, mcp_config={'body_config': {'body': {'value': 'draft'}}})
                config['mcp_binding'] = {**binding, 'mcp_config': {'body_config': {'body': {'value': 'frozen'}}},
                    'input_schema': {}, 'output_schema': None, 'schema_hash': None}
            elif protocol == 'grpc':
                binding = {'service_id': service.pk, 'method_id': method.pk, 'descriptor_file_id': 1,
                    'full_method': '/example.Fixture/Get', 'request_message': 'Request', 'response_message': 'Response',
                    'grpc_config': {'body_config': {'body': {'value': 'frozen'}}}}
                self.get('auto_api', 'ApiInfoGrpcConfig').create(api_info_id=number,
                    grpc_service_id=service.pk, grpc_method_id=method.pk, full_method='/example.Fixture/Get',
                    request_message='Request', response_message='Response', grpc_config={})
                config['grpc_binding'] = binding
            else:
                model = 'ApiInfoWebSocketConfig' if protocol == 'websocket' else 'ApiInfoHttpConfig'
                values = {'api_info_id': number, 'url': '/editing', 'headers': []}
                if protocol != 'websocket':
                    values['method'] = 0
                self.get('auto_api', model).create(**values)
            payload = {'api_info': config}
            revision = self.get('auto_api', 'ApiInfoRevision').create(api_info_id=number, revision_no=1,
                payload=payload, checksum=checksum(payload))
            self.get('auto_api', 'ApiInfoRelease').create(api_info_id=number, revision_id=revision.pk,
                version_no=1, version_label='V1', is_current=True)
            old = deepcopy(payload)
            old['api_info']['url'] = '/obsolete'
            old_revision = self.get('auto_api', 'ApiInfoRevision').create(api_info_id=number, revision_no=2,
                payload=old, checksum=checksum(old))
            self.get('auto_api', 'ApiInfoRelease').create(api_info_id=number, revision_id=old_revision.pk,
                version_no=2, version_label='V2', is_current=False)
        self.convert()
        self.assertEqual(self.runner.info.versions.count(), 10)
        self.assertEqual(set(self.runner.info.versions.values_list('status', flat=True)), {'draft', 'published'})
        self.convert()

    def test_full_conversion_preserves_release_and_draft_ids_and_is_resumable(self):
        before = self.case.update_time
        self.convert()
        self.case.refresh_from_db()
        self.release.refresh_from_db()
        self.step.refresh_from_db()
        self.revision.refresh_from_db()
        self.assertEqual(self.release.pk, 77)
        self.assertEqual(self.release.status, 'published')
        self.assertEqual(self.case.update_time, before)
        self.assertEqual(self.step.release_id, self.case.migration_draft_id)
        self.assertEqual(self.revision.migration_release_id, self.release.pk)
        self.assertEqual(self.release.front_custom, old_payload()['api_case']['front_custom'])
        counts = (self.runner.versions.count(), self.runner.steps.count(), self.runner.scenes.count())
        self.convert()
        self.assertEqual(counts, (self.runner.versions.count(), self.runner.steps.count(), self.runner.scenes.count()))

    def test_report_and_inline_result_keep_conclusion_and_remap_only_owned_identity(self):
        detail = self.get('test_center', 'TestSuiteDetails').create(test_suite_id=1, type=1,
            project_product_id=1, test_env=0, case_id=1, status=1, retry=0, case_sum=8, success=8,
            api_case_revision_id=1, api_case_release_id=77,
            summary_data={'meta': {'api_test_point_ids': [11], 'api_count_by_scenario': True}})
        result = self.get('test_center', 'ExecutionResult').create(source_type='report', target_type='api_case',
            target_id=1, test_env=0, status=1, revision_id=1, release_id=77,
            result_data={'steps': [{'id': 10, 'parameter_id': 11, 'response': {'json': {'id': 10}}}]})
        self.convert()
        detail.refresh_from_db()
        result.refresh_from_db()
        self.assertEqual((detail.case_sum, detail.success, detail.status), (8, 8, 1))
        new_scene = self.runner.scenes.get(case_detailed__release_id=77)
        self.assertEqual(detail.summary_data['meta']['api_test_point_ids'], [new_scene.pk])
        self.assertEqual(result.result_data['steps'][0]['parameter_id'], new_scene.pk)
        self.assertEqual(result.result_data['steps'][0]['response']['json']['id'], 10)
        self.convert()
        detail.refresh_from_db()
        self.assertEqual(detail.summary_data['meta']['api_test_point_ids'], [new_scene.pk])

    def test_missing_interface_revision_blocks_before_any_configuration_write(self):
        self.runner.revisions.filter(pk=1).update(checksum='broken')
        with self.assertRaises(RuntimeError):
            self.runner.preflight()
        self.assertEqual(self.runner.versions.count(), 1)
        self.step.refresh_from_db()
        self.assertIsNone(self.step.release_id)

    @override_settings(STORAGES={'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'}})
    def test_compressed_result_is_copied_without_overwriting_old_file_and_resume_reuses_it(self):
        import json
        from django.core.files.base import ContentFile
        from django.core.files.storage import default_storage
        from src.apps.test_center.services.results.result_file import ExecutionResultFileService
        body = {'steps': [{'id': 10, 'parameter_id': 11, 'response': {'json': {'id': 11}}}]}
        original = ExecutionResultFileService.encode(json.dumps(body).encode())
        old_key = default_storage.save('original-result.json.gz', ContentFile(original))
        result = self.get('test_center', 'ExecutionResult').create(source_type='report', target_type='api_case',
            target_id=1, test_env=0, status=1, revision_id=1, release_id=77,
            result_object_key=old_key, result_file_name='original-result.json.gz')
        self.convert()
        result.refresh_from_db()
        new_key = result.result_object_key
        self.assertNotEqual(new_key, old_key)
        with default_storage.open(old_key, 'rb') as stream:
            self.assertEqual(stream.read(), original)
        copied = json.loads(ExecutionResultFileService.read(default_storage.open(new_key, 'rb')))
        self.assertEqual(copied['steps'][0]['response']['json']['id'], 11)
        self.assertEqual(result.source_snapshot['previous_result_object_key'], old_key)
        self.convert()
        result.refresh_from_db()
        self.assertEqual(result.result_object_key, new_key)

    def test_failed_tree_copy_rolls_back_and_keeps_original_configuration(self):
        payload = old_payload()
        payload['api_case']['callback_checks'] = [{'trigger_step_key': 'step-999'}]
        self.runner.revisions.filter(pk=1).update(payload=payload, checksum=checksum(payload))
        with self.assertRaises(RuntimeError):
            self.runner.preflight()
        with self.assertRaises(RuntimeError):
            self.runner.convert_configurations()
        self.release.refresh_from_db()
        self.assertEqual(self.release.migration_mapping, {})
        self.assertEqual((self.runner.steps.count(), self.runner.scenes.count()), (1, 1))

    def test_verification_detects_corrupted_frozen_scene_before_contract(self):
        self.convert()
        self.runner.scenes.filter(case_detailed__release_id=77).update(ass_json_all={'tampered': True})
        with self.assertRaises(RuntimeError):
            self.runner.verify()

    def test_historical_conversion_remaps_and_validates_nested_resource_references(self):
        from copy import deepcopy
        payload = old_payload()
        second = deepcopy(payload['api_case_detailed'][0])
        second.update(id=20, logical_id='step-20', case_sort=2)
        second['api_case_detailed_parameter'][0].update(id=21, case_detailed=20)
        payload['api_case_detailed'].append(second)
        payload['api_case']['resource_cleanup'] = [{'key': 'fixture', 'api_info_id': 1,
            'trigger_step_key': 'step-10', 'version_updates': [
                {'trigger_step_key': 'step-20', 'api_info_id': 1}]}]
        self.runner.revisions.filter(pk=1).update(payload=payload, checksum=checksum(payload))
        self.convert()
        self.release.refresh_from_db()
        expected = 'step-' + str(self.release.migration_mapping['steps']['20'])
        self.assertEqual(self.release.resource_cleanup[0]['version_updates'][0]['trigger_step_key'], expected)
        rules = deepcopy(self.release.resource_cleanup)
        rules[0]['version_updates'][0]['trigger_step_key'] = 'step-20'
        self.runner.versions.filter(pk=self.release.pk).update(resource_cleanup=rules)
        with self.assertRaises(RuntimeError):
            self.runner.verify()

    def test_frozen_scene_preserves_available_original_update_time(self):
        payload = old_payload()
        payload['api_case_detailed'][0]['api_case_detailed_parameter'][0]['update_time'] = '2026-10-01T10:00:00'
        self.runner.revisions.filter(pk=1).update(payload=payload, checksum=checksum(payload))
        self.convert()
        scene = self.runner.scenes.get(case_detailed__release_id=77)
        self.assertEqual(scene.update_time.isoformat(), '2026-10-01T10:00:00')

    def test_pending_execution_is_not_deleted_or_rebound_implicitly(self):
        detail = self.get('test_center', 'TestSuiteDetails').create(test_suite_id=1, type=1,
            project_product_id=1, test_env=0, case_id=1, status=2, retry=0, case_sum=1)
        with self.assertRaises(RuntimeError):
            self.runner.preflight()
        detail.refresh_from_db()
        self.assertEqual(detail.status, 2)
        self.assertIsNone(detail.api_case_release_id)
