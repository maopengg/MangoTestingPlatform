from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase
from pydantic import ValidationError
from sqlalchemy import Column, Integer, MetaData, Table, create_engine

from src.apps.data_factory.exceptions import DataFactoryError
from src.apps.data_factory.schemas.cleanup_resource import (
    CleanupResourceState, EsCleanupMemberRule, EsCleanupMemberSource, EsCleanupRule, EsCleanupSnapshot,
)
from src.apps.data_factory.services.cleanup.cleanup_membership import CleanupMembershipService as Members
from src.apps.data_factory.services.cleanup.cleanup_resource import DataFactoryCleanupResourceService as Resources
from src.apps.data_factory.services.datasource.elasticsearch import ElasticsearchDatasourceService as ES
from src.apps.data_factory.services.execution.execution_snapshot import DATA_FACTORY_INSERT_SNAPSHOT_KEY


class CleanupMembershipTests(SimpleTestCase):
    def setUp(self):
        self.member_rule = EsCleanupMemberRule(entity_ids=[1], collection_path='members',
            document_id_path='base.id', document_group_path='base.group', document_tenant_path='base.tenant')
        self.snapshot = EsCleanupSnapshot(rule=EsCleanupRule(datasource_alias_id=8, index_template='example',
            document_id_field='group_id', tenant_path='tenant', mode='delete_and_verify',
            member_ownership=self.member_rule), binding_id=9, connection_id=10, connection_version='AUTO_ES',
            index='example', index_uuid='AUTO_UUID', document_id='1001', tenant='7', baseline_absent=True,
            environment=0, row_primary_value='41', document_id_field='group_id',
            member_sources=[EsCleanupMemberSource(entity_id=1, table_name='example_rows', primary_key='_id')])
        self.source = dict(version=2, entity_id=1, database_id=49, database_name='example', schema_name='',
            environment=0, datasource_binding_id=3, connection_version='AUTO_SQL', table_name='example_rows', primary_key='_id')
        self.root = self.item(11, 41, 2001)
        self.child = self.item(12, 42, 2002)
        self.root.execution = SimpleNamespace(project_product_id=3)
        self.root.database = SimpleNamespace(id=49)
        self.root.datasource_binding = SimpleNamespace(id=3)
        self.root.template = SimpleNamespace(cleanup_resources=[])

    def item(self, item_id, primary, identity):
        return SimpleNamespace(id=item_id, execution_id=5, database_id=49, datasource_binding_id=3,
            primary_value=str(primary), data={'_id': primary, 'id': identity, 'group_id': 1001, 'tenant_id': 7},
            insert_sql_params={DATA_FACTORY_INSERT_SNAPSHOT_KEY: deepcopy(self.source)})

    def row_query(self):
        query = Mock()
        query.filter.return_value.order_by.return_value = [self.root, self.child]
        return patch('src.apps.data_factory.services.cleanup.cleanup_membership.DataFactoryQuerySelector.data_factory_execution_item',
            return_value=query)

    def freeze(self):
        with self.row_query():
            self.snapshot.member_rows = Members.rows(self.root, self.snapshot)

    def document(self, ids=(2001, 2002)):
        return {'_id': '1001', '_index': 'example', '_seq_no': 6, '_primary_term': 2,
            '_source': {'tenant': 7, 'members': [{'base': {'id': value, 'group': 1001, 'tenant': 7}} for value in ids]}}

    def test_same_execution_members_and_partial_sync_are_owned_but_unknown_and_duplicate_are_not(self):
        self.freeze()
        for ids in ((2001, 2002), (2001,)):
            Resources.check_owner(self.document(ids), self.snapshot)
        for ids in ((), (9999,), (2001, 9999), (2001, 2001)):
            with self.subTest(ids=ids), self.assertRaises(DataFactoryError):
                Resources.check_owner(self.document(ids), self.snapshot)

    def test_root_tenant_does_not_override_foreign_missing_or_wrong_group_member(self):
        self.freeze()
        for key, value in (('id', None), ('id', True), ('group', 1002), ('tenant', 8), ('tenant', None)):
            document = self.document()
            document['_source']['members'][1]['base'][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(DataFactoryError):
                Resources.check_owner(document, self.snapshot)
        for members in (None, {}, [None], [{}]):
            document = self.document()
            document['_source']['members'] = members
            with self.subTest(members=members), self.assertRaises(DataFactoryError):
                Resources.check_owner(document, self.snapshot)

    def test_cross_binding_tenant_storage_and_duplicate_business_id_cannot_be_frozen(self):
        mutations = [(self.child.__dict__, 'datasource_binding_id', 4),
            (self.child.data, 'tenant_id', 8), (self.child.data, '_id', 999), (self.child.data, 'id', 2001),
            (self.child.insert_sql_params[DATA_FACTORY_INSERT_SNAPSHOT_KEY], 'table_name', 'another_table')]
        for container, key, value in mutations:
            old = container[key]
            container[key] = value
            with self.subTest(key=key), self.row_query(), self.assertRaises(DataFactoryError):
                Members.rows(self.root, self.snapshot)
            container[key] = old

    def test_member_proof_is_persisted_and_cannot_follow_later_identity_changes(self):
        self.root.cleanup_resources = CleanupResourceState(snapshots=[self.snapshot]).model_dump(mode='json')
        binding = SimpleNamespace(id=9, database_id=10, database=SimpleNamespace(
            update_time=SimpleNamespace(isoformat=lambda: 'AUTO_ES')))
        with self.row_query(), patch.object(Resources, 'resolve_binding', return_value=binding), \
                patch('src.apps.data_factory.services.cleanup.cleanup_resource.CleanupPersistenceService.save') as save:
            state = Resources.validate_snapshot(self.root)
            self.assertEqual([r.document_id for r in state.snapshots[0].member_rows], ['2001', '2002'])
            save.assert_called_once()
            self.child.data['id'] = 2003
            with self.assertRaises(DataFactoryError):
                Resources.validate_snapshot(self.root)

    def test_unknown_member_never_sends_delete_even_when_root_tenant_matches(self):
        self.freeze()
        with patch.object(ES, 'document', return_value=self.document((2001, 9999))) as request:
            with self.assertRaises(DataFactoryError):
                Resources.sample(self.snapshot, SimpleNamespace(), allow_delete=True, member_item=self.root)
            self.assertEqual(request.call_count, 1)
            self.assertFalse(request.call_args.kwargs.get('delete', False))

    def test_sql_member_or_unrelated_row_in_same_group_blocks_delete_and_connection_is_returned(self):
        self.freeze()
        engine = create_engine('sqlite://')
        self.addCleanup(engine.dispose)
        table = Table('example_rows', MetaData(), Column('_id', Integer, primary_key=True),
            Column('group_id', Integer), Column('tenant_id', Integer))
        table.create(engine)
        with engine.begin() as connection:
            connection.execute(table.insert().values(_id=999, group_id=1001, tenant_id=7))
        with self.row_query(), \
                patch('src.apps.data_factory.services.datasource.datasource_target.DatasourceTargetService.from_snapshot'), \
                patch('src.apps.data_factory.services.datasource.datasource.DataFactoryDatasourceResolver.require_binding_permission'), \
                patch('src.apps.data_factory.services.datasource.datasource.DataFactoryDatasource.get_worker_engine', return_value=(engine, False)), \
                patch('src.apps.data_factory.services.sql.factory_sql_execution.DataFactorySqlExecutionService.execute',
                    side_effect=lambda **kw: (kw['callback']()[0], None)), \
                patch.object(engine, 'dispose', wraps=engine.dispose) as dispose, \
                patch.object(ES, 'document', return_value=self.document()) as request:
            with self.assertRaises(DataFactoryError):
                Resources.sample(self.snapshot, SimpleNamespace(), allow_delete=True, member_item=self.root)
            self.assertEqual(request.call_count, 1)
            dispose.assert_called_once()

    def test_zero_sql_permits_only_versioned_delete_and_response_is_not_final_verification(self):
        self.freeze()
        document = self.document()
        with patch.object(Members, 'require_sql_absent') as sql, \
                patch.object(ES, 'document', side_effect=[document, {'result': 'deleted'}]) as request:
            self.assertFalse(Resources.sample(self.snapshot, SimpleNamespace(), allow_delete=True, member_item=self.root))
            sql.assert_called_once_with(self.root, self.snapshot)
            self.assertEqual(request.call_args.kwargs['expected'], document)
            self.assertTrue(request.call_args.kwargs['delete'])
            self.assertIn('members', request.call_args_list[0].kwargs['tenant_path'])
        # 迟到写回新增无关成员，不能用旧成功或旧归属再次删除。
        with patch.object(ES, 'document', return_value=self.document((2001, 2002, 9999))), self.assertRaises(DataFactoryError):
            Resources.sample(self.snapshot, SimpleNamespace(), allow_delete=True, member_item=self.root)

    def test_real_sql_zero_check_is_tenant_and_group_scoped_and_closes_connection(self):
        self.freeze()
        engine = create_engine('sqlite://')
        self.addCleanup(engine.dispose)
        table = Table('example_rows', MetaData(), Column('_id', Integer, primary_key=True),
            Column('group_id', Integer), Column('tenant_id', Integer))
        table.create(engine)
        with engine.begin() as connection:
            connection.execute(table.insert(), [dict(_id=901, group_id=1002, tenant_id=7),
                dict(_id=902, group_id=1001, tenant_id=8)])
        original = engine.connect()
        with self.row_query(), \
                patch('src.apps.data_factory.services.datasource.datasource_target.DatasourceTargetService.from_snapshot'), \
                patch('src.apps.data_factory.services.datasource.datasource.DataFactoryDatasourceResolver.require_binding_permission'), \
                patch('src.apps.data_factory.services.datasource.datasource.DataFactoryDatasource.get_worker_engine', return_value=(engine, True)), \
                patch('src.apps.data_factory.services.sql.factory_sql_execution.DataFactorySqlExecutionService.execute',
                    side_effect=lambda **kw: (kw['callback']()[0], None)) as audit, \
                patch.object(engine, 'connect', return_value=original):
            Members.require_sql_absent(self.root, self.snapshot)
            self.assertIn('tenant_id', str(audit.call_args.kwargs['statement']))
            self.assertIn('LIMIT', str(audit.call_args.kwargs['statement']))
        self.assertTrue(original.closed)
        with engine.connect() as connection:
            self.assertEqual(len(connection.execute(table.select()).all()), 2)

    def test_missing_proof_baseline_and_member_context_are_fail_closed(self):
        with self.assertRaises(DataFactoryError):
            Resources.check_owner(self.document(), self.snapshot)
        self.freeze()
        self.snapshot.baseline_absent = False
        with self.assertRaises(DataFactoryError):
            Resources.check_owner(self.document(), self.snapshot)
        self.snapshot.baseline_absent = True
        with patch.object(ES, 'document', return_value=self.document()), self.assertRaises(DataFactoryError):
            Resources.sample(self.snapshot, SimpleNamespace(), allow_delete=True)

    def test_member_rule_rejects_credential_wildcard_duplicate_and_boolean_entity(self):
        for changes in ({'entity_ids': [1, 1]}, {'entity_ids': [True]}, {'entity_ids': [0]},
                        {'document_id_path': '*'}, {'document_tenant_path': 'auth.token'}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                EsCleanupMemberRule.model_validate({**self.member_rule.model_dump(), **changes})

    def test_member_schema_is_exposed_by_the_same_mcp_rule_contract(self):
        schema = EsCleanupRule.model_json_schema()
        self.assertIn('member_ownership', schema['properties'])
        self.assertIn('entity_ids', schema['$defs']['EsCleanupMemberRule']['properties'])

    def test_contract_group_header_and_member_entities_share_only_the_original_execution(self):
        self.snapshot.rule.member_ownership.entity_ids = [1, 2]
        self.snapshot.member_sources.append(EsCleanupMemberSource(entity_id=2, table_name='example_children', primary_key='_id'))
        self.child.insert_sql_params[DATA_FACTORY_INSERT_SNAPSHOT_KEY].update(entity_id=2, table_name='example_children')
        query = Mock()
        query.filter.return_value.order_by.return_value = [self.root, self.child]
        with patch('src.apps.data_factory.services.cleanup.cleanup_membership.DataFactoryQuerySelector.data_factory_execution_item',
                return_value=query):
            rows = Members.rows(self.root, self.snapshot)
            query.filter.assert_called_once_with(execution_id=5)
        self.assertEqual([r.document_id for r in rows], ['2001', '2002'])

    def test_member_source_must_match_root_product_binding_and_have_all_identity_fields(self):
        entity = SimpleNamespace(id=1, datasource_alias_id=6)
        source = SimpleNamespace(id=1, table_name='example_rows', primary_key='_id', schema_name='')
        with patch('src.apps.data_factory.services.cleanup.cleanup_membership.DataFactoryEntity.objects') as entities, \
                patch('src.apps.data_factory.services.cleanup.cleanup_membership.DataFactoryField.objects') as fields:
            entities.filter.return_value.first.return_value = source
            fields.filter.return_value.values_list.return_value = ['_id', 'id', 'tenant_id', 'group_id']
            Members.sources(self.member_rule, entity, 3)
            entities.filter.assert_called_once_with(id=1, project_product_id=3, datasource_alias_id=6)
            fields.filter.return_value.values_list.return_value = ['_id', 'id', 'tenant_id']
            with self.assertRaises(DataFactoryError):
                Members.sources(self.member_rule, entity, 3)
            entities.filter.return_value.first.return_value = None
            with self.assertRaises(DataFactoryError):
                Members.sources(self.member_rule, entity, 3)

    def test_worker_rebuild_keeps_frozen_member_proof_and_original_snapshot(self):
        self.freeze()
        raw = CleanupResourceState(snapshots=[self.snapshot], sql_cleaned=True).model_dump(mode='json')
        restored = CleanupResourceState.model_validate(deepcopy(raw))
        Resources.check_owner(self.document(), restored.snapshots[0])
        with patch.object(ES, 'document', return_value=self.document()), \
                patch.object(Members, 'require_sql_absent'), self.assertRaises(DataFactoryError):
            Resources.sample(restored.snapshots[0], SimpleNamespace(), allow_delete=True,
                member_item=self.root, expected_version=(5, 2))
        self.assertEqual(restored.model_dump(mode='json'), raw)

    def test_complete_member_documents_are_not_persisted_in_datasource_audit(self):
        with patch('src.apps.data_factory.services.datasource.elasticsearch.SqlExecutionAuditService.call') as audit:
            ES.document(SimpleNamespace(), 'example', '1001', tenant_path='tenant,members')
        document = self.document()
        document['_source']['members'][0]['secret'] = 'AUTO_SENSITIVE_TEST_VALUE'
        summary = audit.call_args.kwargs['result_summary'](document)
        self.assertNotIn('_source', summary['result'])
        self.assertEqual(summary['row_count'], 1)
        self.assertNotIn('AUTO_SENSITIVE_TEST_VALUE', str(summary))

    def test_101_members_and_parallel_probes_do_not_share_or_expand_ownership(self):
        query = Mock()
        query.filter.return_value.order_by.return_value = [self.item(11 + i, 41 + i, 2001 + i) for i in range(101)]
        with patch('src.apps.data_factory.services.cleanup.cleanup_membership.DataFactoryQuerySelector.data_factory_execution_item',
                return_value=query):
            self.snapshot.member_rows = Members.rows(self.root, self.snapshot)
        document = self.document(range(2001, 2102))

        def probe(index):
            snapshot = self.snapshot.model_copy(deep=True)
            value = deepcopy(document)
            if index % 2:
                value['_source']['members'].append({'base': {'id': 9999, 'tenant': 7, 'group': 1001}})
                with self.assertRaises(DataFactoryError):
                    Resources.check_owner(value, snapshot)
            else:
                Resources.check_owner(value, snapshot)
            return len(snapshot.member_rows)

        with ThreadPoolExecutor(max_workers=10) as executor:
            self.assertEqual(list(executor.map(probe, range(100))), [101] * 100)
        self.assertEqual(len(self.snapshot.member_rows), 101)
