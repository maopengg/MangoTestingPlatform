import json
import threading
from contextlib import ExitStack, nullcontext
from copy import deepcopy
from types import SimpleNamespace as N
from unittest.mock import Mock, patch

from django.test import SimpleTestCase
from pydantic import ValidationError

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.schemas.resource_cleanup import ApiRedisCleanupRule, ApiRedisResourceProof, ApiResourceTargetSnapshot
from src.apps.auto_api.services.resource_cleanup.redis_cleanup import ApiRedisResourceCleanupService as RedisService
from src.apps.auto_api.services.resource_cleanup.resource_cleanup import ApiResourceCleanupService as Service
from src.apps.auto_api.services.resource_cleanup.resource_cleanup_io import ApiResourceCleanupIO as IO
from src.apps.auto_api.selectors.resource_cleanup import ApiResourceCleanupSelector
from src.apps.data_factory.services.datasource.redis_cleanup import RedisCleanupDatasourceService as Redis
from src.apps.data_factory.services.sql.sql_execution_audit import SqlExecutionAuditService as Audit
from src.apps.data_factory.services.cleanup.cleanup_history import ResourceCleanupHistoryService as History
from src.apps.data_factory.services.pool.protocol_pool import ProtocolPoolRegistry


def rule_data(**changes):
    return {'resource_type': 'redis', 'key': 'cache', 'trigger_step_key': 'step-10', 'api_info_id': 20,
            'redis_datasource_alias_id': 3, 'tenant_cache_key': 'tenant',
            'owner_execution_cache_key': 'df.fixture.__execution_id', 'owner_item_alias': 'root',
            'request_identity_path': 'params.objectId', 'request_tenant_path': 'headers.tenant_id',
            'key_template': 'example:{tenant}:{id}', **changes}


class RedisResourceCleanupTests(SimpleTestCase):
    def setUp(self):
        self.now, self.calls = 0, []
        self.values = {('example:7:9001', None): b'AUTO_PRIVATE_VALUE'}
        self.lock = threading.Lock()
        self.rule = ApiRedisCleanupRule.model_validate(rule_data())
        self.target = ApiResourceTargetSnapshot(binding_id=3, database_id=4, connection_version='v1',
                                               database_name='', schema_name='', redis_db=0)
        self.proof = ApiRedisResourceProof(target=self.target, owner_source='factory', owner_id=5,
            owner_item_id=6, trace_id=8, tenant='7', identity='9001', request_identity='9001',
            owner_digest='a' * 64, redis_key='example:7:9001', request_sent=True)
        self.record = N(id=9, trace_id=8, trace=N(id=8), case=N(project_product_id=1),
            test_env=0, status='sent', error_message='', cleanup_token='AUTO',
            rule=self.rule.model_dump(mode='json'), proof=self.proof.model_dump(mode='json'))
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.operation = stack.enter_context(patch.object(Redis, 'operation', side_effect=self.redis))
        self.claim = stack.enter_context(patch.object(Service, 'claim', side_effect=lambda _, **kw: nullcontext(True)))
        stack.enter_context(patch.object(Service, 'check'))
        stack.enter_context(patch.object(Service, 'context', return_value={'case_id': 1}))
        stack.enter_context(patch.object(Service, 'persist', side_effect=self.persist))
        stack.enter_context(patch.object(IO, 'binding', return_value=(N(), self.target)))
        self.history = stack.enter_context(patch.object(History, 'append'))
        self.confirm = stack.enter_context(patch.object(Audit, 'confirm_resource_requests'))

    def redis(self, target, key, field=None, *, expected=None):
        with self.lock:
            self.calls.append((key, field, expected is not None))
            current = self.values.get((key, field))
            if expected is None:
                return current
            if current is None:
                return 0
            if current != expected:
                return -1
            self.values.pop((key, field))
            return 1

    def persist(self, record, proof, **changes):
        record.proof = deepcopy(proof.model_dump(mode='json'))
        for key, value in changes.items():
            setattr(record, key, value)

    def pause(self, seconds):
        self.now += seconds

    def cleanup(self):
        RedisService.cleanup(self.record, clock=lambda: self.now, pause=self.pause)

    def test_string_cleanup_observes_full_window_and_keeps_only_fingerprint(self):
        self.cleanup()
        self.assertEqual(self.record.status, 'cleaned')
        self.assertEqual(self.values, {})
        self.assertGreaterEqual(self.now, 16)
        self.assertTrue(self.record.proof['verified'])
        self.assertGreaterEqual(self.record.proof['absent_samples'], 2)
        self.assertNotIn('AUTO_PRIVATE_VALUE', json.dumps(self.record.proof))

    def test_unsent_request_never_deletes_a_target_that_appeared_later(self):
        self.record.proof['request_sent'] = False
        self.cleanup()
        self.operation.assert_not_called()
        self.assertEqual(self.values[('example:7:9001', None)], b'AUTO_PRIVATE_VALUE')
        self.assertEqual(self.record.status, 'cleaned')
        self.assertFalse(self.record.proof['verified'])

    def test_hash_cleanup_removes_only_one_field(self):
        self.record.rule = rule_data(key_template='example:{tenant}', hash_field_template='{id}')
        self.record.proof.update(redis_key='example:7', hash_field='9001')
        self.values = {('example:7', '9001'): b'AUTO_A', ('example:7', '9002'): b'AUTO_B'}
        self.cleanup()
        self.assertEqual(self.values, {('example:7', '9002'): b'AUTO_B'})

    def test_explicit_retry_revalidates_even_when_original_record_was_cleaned(self):
        self.cleanup()
        previous = self.now
        self.values[('example:7:9001', None)] = b'AUTO_PRIVATE_VALUE'
        RedisService.cleanup(self.record, clock=lambda: self.now, pause=self.pause, force=True)
        self.claim.assert_called_with(self.record, force=True)
        self.assertEqual(self.values, {})
        self.assertGreaterEqual(self.now - previous, 16)
        self.assertTrue(self.record.proof['verified'])

    def test_changed_value_is_not_deleted(self):
        self.record.proof['value_digest'] = Redis.digest(b'AUTO_OLD')
        with self.assertRaises(AutoApiError):
            self.cleanup()
        self.assertEqual(self.record.status, 'failed')
        self.assertIn(('example:7:9001', None), self.values)
        self.assertFalse(any(write for _, _, write in self.calls))

    def test_change_between_read_and_delete_is_rejected_by_atomic_compare(self):
        def operation(target, key, field=None, *, expected=None):
            if expected is not None:
                self.values[(key, field)] = b'AUTO_NEW_OWNER_VALUE'
            return self.redis(target, key, field, expected=expected)
        self.operation.side_effect = operation
        with self.assertRaises(AutoApiError):
            self.cleanup()
        self.assertEqual(self.values[('example:7:9001', None)], b'AUTO_NEW_OWNER_VALUE')
        self.assertFalse(self.record.proof['verified'])

    def test_interrupted_delete_resumes_original_snapshot_without_replaying_business_request(self):
        def interrupt(target, key, field=None, *, expected=None):
            result = self.redis(target, key, field, expected=expected)
            if expected is not None:
                error = TimeoutError('AUTO_RESPONSE_LOST')
                error._datasource_audit_request_id = 'AUTO_REQUEST'
                raise error
            return result
        self.operation.side_effect = interrupt
        with self.assertRaises(AutoApiError):
            self.cleanup()
        self.assertEqual(self.record.status, 'failed')
        frozen = json.loads(json.dumps(self.record.proof))
        self.assertTrue(frozen['delete_requested'])
        self.assertEqual(self.values, {})
        self.record.proof = frozen
        self.operation.side_effect = self.redis
        self.calls.clear()
        self.cleanup()
        self.assertEqual(self.record.status, 'cleaned')
        self.assertFalse(any(write for _, _, write in self.calls))
        self.confirm.assert_called_with(['AUTO_REQUEST'])

    def test_long_sample_gap_restarts_full_observation(self):
        self.values.clear()
        def pause(seconds):
            self.now += 10 if self.now == 0 else seconds
        RedisService.cleanup(self.record, clock=lambda: self.now, pause=pause)
        self.assertGreaterEqual(self.now, 26)
        self.assertTrue(self.record.proof['verified'])

    def test_late_write_requires_a_new_full_window(self):
        self.values.clear()
        def pause(seconds):
            self.now += seconds
            if self.now == 3:
                self.values[('example:7:9001', None)] = b'AUTO_LATE'
        RedisService.cleanup(self.record, clock=lambda: self.now, pause=pause)
        self.assertGreaterEqual(self.now, 19)
        self.assertEqual(self.values, {})

    def test_tampered_target_is_rejected_before_redis_access(self):
        self.record.proof['redis_key'] = 'example:other:9001'
        with self.assertRaises(AutoApiError):
            self.cleanup()
        self.operation.assert_not_called()

    def test_assertion_failure_still_runs_redis_finalizer(self):
        from src.apps.auto_api.tests import test_api_case_recovery as fixtures
        helper = fixtures.ApiCaseRecoveryTests('test_success_runs_recovery_only_after_main')
        runtime = helper.lifecycle_runtime([helper.step(1), helper.step(2, True)], {1: RuntimeError('AUTO_ASSERT')})
        runtime.resource_cleanup_manager = N(trace=N(id=8), cleanup=self.cleanup)
        with patch.object(ApiResourceCleanupSelector, 'trace_summary', return_value=[]):
            runtime.test_case()
        self.assertEqual(self.values, {})
        self.assertEqual(self.record.status, 'cleaned')


class RedisRuleAndRegistrationTests(SimpleTestCase):
    def test_manager_registers_redis_for_get_and_captures_before_assertions(self):
        from src.apps.auto_api.services.resource_cleanup.resource_cleanup import ApiResourceExecutionManager
        manager = ApiResourceExecutionManager(N(), N(), N(), [rule_data()])
        manager.activate(10, 30)
        record = N(rule=rule_data())
        with patch.object(RedisService, 'prepare', return_value=record) as prepare, \
                patch.object(RedisService, 'mark_sent') as sent, \
                patch.object(RedisService, 'capture') as capture:
            records = manager.before_request(N(method='GET'), 20, 0)
            self.assertEqual(records, [record])
            manager.after_response(records, N())
        prepare.assert_called_once()
        sent.assert_called_once_with(record)
        capture.assert_called_once_with(record)
        with self.assertRaises(AutoApiError):
            manager.activate(10, 30, retries=2)

    def test_unsafe_targets_and_missing_ownership_are_rejected(self):
        for change in ({'key_template': '*'}, {'key_template': 'shared'},
                       {'key_template': '{password}:{id}'}, {'owner_execution_cache_key': None},
                       {'request_identity_path': 'response.objectId'}):
            with self.subTest(change=change), self.assertRaises(ValidationError):
                ApiRedisCleanupRule.model_validate(rule_data(**change))

    def test_registration_checks_same_execution_tenant_request_and_baseline(self):
        from src.apps.auto_api.services.resource_cleanup.resource_cleanup import ApiResourceExecutionManager
        from src.apps.data_factory.selectors.querysets import DataFactoryQuerySelector
        from src.apps.data_factory.constants import EXECUTION_OWNER_CONTEXT_KEY
        manager = N(case=N(id=1, project_product_id=2), trace=N(id=8, trace_id='AUTO_TRACE'),
                    step_id=10, parameter_id=30, setup=N(test_data=Mock()))
        manager.setup.test_data.get_cache.side_effect = lambda key: '5' if key.startswith('df.') else '7'
        item = N(id=6, execution_id=5, primary_value='1', insert_data={'id': '9001'},
                 datasource_binding_id=11, data={'id': '9001', 'tenant_id': '7'},
                 execution=N(context={EXECUTION_OWNER_CONTEXT_KEY: {'trace_id': 8}}))
        request = N(protocol_type='http', method='GET', url='https://example.com/read?objectId=9001',
                    params=None, request_body=None, headers={'tenant_id': '7'})
        record = N(id=9, cleanup_token='', rule=rule_data())
        target = ApiResourceTargetSnapshot(binding_id=3, database_id=4, connection_version='v1',
                                           database_name='', schema_name='', redis_db=0)
        with patch.object(DataFactoryQuerySelector, 'redis_cleanup_owner_items', return_value=[item]), \
                patch.object(IO, 'binding', return_value=(N(), target)), \
                patch.object(Redis, 'operation', return_value=None), \
                patch('src.apps.auto_api.services.resource_cleanup.redis_cleanup.ApiCaseExecutionResource.objects') as rows, \
                patch.object(Service, 'persist') as persist:
            rows.create.return_value = record
            RedisService.prepare(manager, ApiRedisCleanupRule.model_validate(rule_data()), request, 0)
            proof = rows.create.call_args.kwargs['proof']
            self.assertEqual(proof['identity'], '9001')
            self.assertEqual(proof['redis_key'], 'example:7:9001')
            self.assertEqual(proof['trace_id'], 8)
            self.assertFalse(proof['request_sent'])
            persist.assert_not_called()
            rows.create.reset_mock()
            item.execution.context[EXECUTION_OWNER_CONTEXT_KEY]['trace_id'] = 999
            with self.assertRaises(AutoApiError):
                RedisService.prepare(manager, ApiRedisCleanupRule.model_validate(rule_data()), request, 0)
            rows.create.assert_not_called()

    def test_redis_history_uses_redis_proof_not_sql_es_proof(self):
        from src.apps.data_factory.enums.cleanup_history import ResourceCleanupEventEnum
        proof = ApiRedisResourceProof(target=ApiResourceTargetSnapshot(binding_id=1, database_id=2,
            connection_version='v1', database_name='', schema_name='', redis_db=0),
            owner_source='factory', owner_id=1, trace_id=2, tenant='7', identity='9', request_identity='9',
            owner_digest='a' * 64, redis_key='example:7:9')
        record = N(rule=rule_data(), proof=proof.model_dump(mode='json'))
        with patch.object(Service, 'persist') as persist:
            History.append(ResourceCleanupEventEnum.STARTED, resource=record)
        self.assertIsInstance(persist.call_args.args[1], ApiRedisResourceProof)
        self.assertEqual(persist.call_args.kwargs['_history_entry']['kind'], ResourceCleanupEventEnum.STARTED.value)

    def test_transport_audit_does_not_record_raw_values_or_keys(self):
        original = Redis.operation
        client = N(get=Mock(return_value=b'AUTO_DOWNLOAD_TOKEN'), eval=Mock(return_value=1))
        operations = []
        def audit(target, operation, callback, **kwargs):
            result = callback()
            operations.append((operation, kwargs['result_summary'](result)))
            return result
        with patch.object(ProtocolPoolRegistry, 'borrow', return_value=nullcontext(client)), \
                patch.object(Audit, 'call', side_effect=audit):
            self.assertEqual(original(N(), 'example:7:9001'), b'AUTO_DOWNLOAD_TOKEN')
            self.assertEqual(original(N(), 'example:7:9001', expected=b'AUTO_DOWNLOAD_TOKEN'), 1)
        serialized = json.dumps(operations)
        self.assertNotIn('AUTO_DOWNLOAD_TOKEN', serialized)
        self.assertNotIn('example:7:9001', serialized)
        self.assertIn('conditional_del', serialized)
