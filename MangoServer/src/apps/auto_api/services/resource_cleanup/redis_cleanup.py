"""API副作用Redis清理：复用执行资源台账，目标来自同执行已证明归属的资源。"""
import json
from time import monotonic

from django.utils import timezone

from src.apps.auto_api.enums.resource_cleanup import ApiResourceCleanupStatus as State
from src.apps.auto_api.models import ApiCaseExecutionResource
from src.apps.auto_api.schemas.resource_cleanup import ApiRedisCleanupRule, ApiRedisResourceProof, ApiResourceProof
from src.apps.auto_api.services.resource_cleanup.resource_cleanup_io import ApiResourceCleanupIO as IO
from src.apps.data_factory.services.datasource.redis_cleanup import RedisCleanupDatasourceService as Redis
from src.apps.data_factory.services.sql.sql_execution_audit import SqlExecutionAuditService as Audit
from src.apps.data_factory.services.cleanup.cleanup_history import ResourceCleanupHistoryService as History
from src.apps.data_factory.enums.cleanup_history import ResourceCleanupEventEnum as Event
from src.apps.data_factory.enums.audit import DatasourceAuditSourceEnum, DatasourceAuditStageEnum
from src.common.exceptions import MangoServerError


class ApiRedisResourceCleanupService:
    MAX_DELETES = 3

    @staticmethod
    def owner(manager, rule, env):
        from src.apps.auto_api.services.resource_cleanup.resource_cleanup import resource_scalar
        if rule.owner_resource_key:
            from src.apps.auto_api.selectors.resource_cleanup import ApiResourceCleanupSelector
            source = ApiResourceCleanupSelector.owned_source(manager.trace.id, rule.owner_resource_key, manager.case.id)
            if source is None or source.test_env != env or source.rule.get('resource_type') == 'redis':
                IO.fail('Redis归属必须来自本轮已确认创建的SQL/API资源')
            proof = ApiResourceProof.model_validate(source.proof)
            if not proof.root or proof.rejection_confirmed:
                IO.fail('原API资源未确认创建，不能登记Redis删除所有权')
            return 'api_resource', source.id, None, proof.root, source.proof
        from src.apps.data_factory.selectors.querysets import DataFactoryQuerySelector
        from src.apps.data_factory.constants import EXECUTION_OWNER_CONTEXT_KEY
        execution_id = resource_scalar(manager.setup.test_data.get_cache(rule.owner_execution_cache_key))
        if not execution_id.isdecimal():
            IO.fail('Redis归属的工厂执行编号必须来自本轮工厂缓存')
        items = DataFactoryQuerySelector.redis_cleanup_owner_items(int(execution_id), rule.owner_item_alias,
                                                                  manager.case.project_product_id, env)
        if len(items) != 1:
            IO.fail('无法唯一定位同环境、同产品的本轮工厂明细')
        item = items[0]
        owner = (item.execution.context or {}).get(EXECUTION_OWNER_CONTEXT_KEY) or {}
        if owner.get('trace_id') != manager.trace.id or not item.primary_value or not item.insert_data:
            IO.fail('工厂明细不属于当前执行或缺少本轮落库证据，禁止接管存量Redis目标')
        return 'factory', item.execution_id, item.id, item.data, {
            'execution_id': item.execution_id, 'item_id': item.id, 'primary_value': item.primary_value,
            'binding_id': item.datasource_binding_id, 'owner': owner}

    @classmethod
    def prepare(cls, manager, rule, request, env):
        from src.apps.auto_api.services.resource_cleanup.resource_cleanup import (
            ApiResourceCleanupService as Service, resource_scalar, resource_path)
        from src.apps.system.services.runtime_center.process_identity import RuntimeProcessIdentity
        if request.protocol_type != 'http':
            IO.fail('Redis副作用登记只支持明确配置的HTTP业务请求')
        kind, owner_id, item_id, data, evidence = cls.owner(manager, rule, env)
        tenant = resource_scalar(manager.setup.test_data.get_cache(rule.tenant_cache_key))
        if resource_scalar(data.get(rule.tenant_field)) != tenant:
            IO.fail('Redis归属记录的租户与当前执行不符')
        identity = resource_scalar(data.get(rule.identity_field))
        request_identity = resource_scalar(data.get(rule.request_identity_field))
        body = request.request_body
        if isinstance(body, str):
            try:
                body = json.loads(body)
            except ValueError:
                IO.fail('Redis归属核验需要可解析的实际请求正文')
        import httpx
        effective = httpx.Request(request.method, request.url, params=request.params).url.params
        if any(len(effective.get_list(name)) != 1 for name in effective):
            IO.fail('Redis归属请求不允许重复的查询参数，禁止模糊匹配对象标识')
        outbound = {'body': body, 'params': dict(effective),
                    'headers': {key.lower(): value for key, value in (request.headers or {}).items()}}
        actual = resource_path(outbound, rule.request_identity_path)
        if resource_scalar(actual) != request_identity:
            IO.fail('实际请求中的对象标识与本轮所有权记录不符')
        if resource_scalar(resource_path(outbound, rule.request_tenant_path)) != tenant:
            IO.fail('实际请求的租户与本轮所有权记录不符，禁止登记Redis目标')
        values = {'tenant': tenant, 'id': identity, 'request_id': request_identity}
        key = rule.key_template.format(**values)
        field = rule.hash_field_template.format(**values) if rule.hash_field_template is not None else None
        if len(key) > 512 or (field is not None and len(field) > 256):
            IO.fail('Redis渲染后的精确key或hash field过长，请修正规则')
        target, snapshot = IO.binding(rule.redis_datasource_alias_id, manager.case.project_product_id, env, redis=True)
        context = {'case_id': manager.case.id, 'trace_id': manager.trace.trace_id,
                   'source_type': DatasourceAuditSourceEnum.API_CASE_RESOURCE.value, 'source_id': manager.case.id,
                   'source_stage': DatasourceAuditStageEnum.EXTERNAL_CLEANUP.value, 'test_env': env}
        with Audit.source(context):
            if Redis.operation(target, key, field) is not None:
                IO.fail('Redis精确目标在请求前已存在；禁止接管或删除存量key/hash field')
        proof = ApiRedisResourceProof(target=snapshot, owner_source=kind, owner_id=owner_id,
            owner_item_id=item_id, trace_id=manager.trace.id, tenant=tenant, identity=identity,
            request_identity=request_identity, owner_digest=History.digest(evidence), redis_key=key,
            hash_field=field, execution_owner=RuntimeProcessIdentity.current())
        record = ApiCaseExecutionResource.objects.create(case=manager.case, trace=manager.trace,
            step_id=manager.step_id, parameter_id=manager.parameter_id, test_env=env, rule_key=rule.key,
            rule=rule.model_dump(mode='json'), proof=proof.model_dump(mode='json'))
        return record

    @staticmethod
    def mark_sent(record):
        from src.apps.auto_api.services.resource_cleanup.resource_cleanup import ApiResourceCleanupService as Service
        proof = ApiRedisResourceProof.model_validate(record.proof)
        proof.request_sent = True
        Service.persist(record, proof, status=State.SENT.value)

    @staticmethod
    def target(record, rule, proof):
        if proof.trace_id != record.trace_id or not proof.baseline_absent:
            IO.fail('Redis资源证明与原执行不符')
        expected = {'tenant': proof.tenant, 'id': proof.identity, 'request_id': proof.request_identity}
        if (rule.key_template.format(**expected) != proof.redis_key
                or (rule.hash_field_template.format(**expected) if rule.hash_field_template is not None else None)
                != proof.hash_field):
            IO.fail('Redis冻结目标与归属规则不一致，禁止扩大清理范围')
        target, _ = IO.binding(rule.redis_datasource_alias_id, record.case.project_product_id, record.test_env,
                               redis=True, frozen=proof.target)
        return target

    @classmethod
    def capture(cls, record):
        from src.apps.auto_api.services.resource_cleanup.resource_cleanup import ApiResourceCleanupService as Service
        rule, proof = ApiRedisCleanupRule.model_validate(record.rule), ApiRedisResourceProof.model_validate(record.proof)
        target = cls.target(record, rule, proof)
        try:
            with Audit.source(Service.context(record)):
                value = Redis.operation(target, proof.redis_key, proof.hash_field)
        except Exception as error:
            request_id = getattr(error, '_datasource_audit_request_id', None)
            if request_id and request_id not in proof.uncertain_request_ids:
                proof.uncertain_request_ids.append(request_id)
                Service.persist(record, proof)
            raise
        if value is not None:
            proof.value_digest = Redis.digest(value)
            Service.persist(record, proof, status=State.OWNED.value)

    @classmethod
    def preview(cls, record):
        from src.apps.auto_api.services.resource_cleanup.resource_cleanup import ApiResourceCleanupService as Service
        rule, proof = ApiRedisCleanupRule.model_validate(record.rule), ApiRedisResourceProof.model_validate(record.proof)
        target = cls.target(record, rule, proof)
        with Audit.source(Service.context(record)):
            value = Redis.operation(target, proof.redis_key, proof.hash_field)
        return {'target_exists': value is not None,
                'value_matches': value is None or proof.value_digest is None or Redis.digest(value) == proof.value_digest}

    @classmethod
    def cleanup(cls, record, *, clock=None, pause=None, force=False):
        from src.apps.auto_api.services.resource_cleanup.resource_cleanup import ApiResourceCleanupService as Service
        from src.apps.data_factory.services.governance.infrastructure import DatasourceInfrastructureService as Infra
        from src.apps.task_center.services.execution.cooperative_executor import cooperative_sleep
        clock, pause = clock or monotonic, pause or cooperative_sleep
        with (Service.claim(record, force=True) if force else Service.claim(record)) as claimed:
            if not claimed:
                return
            rule = ApiRedisCleanupRule.model_validate(record.rule)
            proof = ApiRedisResourceProof.model_validate(record.proof)
            History.append(Event.STARTED, resource=record, snapshot_digest=History.digest(record.rule))
            try:
                proof.verified, proof.verified_at = False, None
                if not proof.request_sent:
                    Service.persist(record, proof, status=State.CLEANED.value, error_message='')
                    return
                target = cls.target(record, rule, proof)
                deadline, last_sample, final_samples, deletes = None, None, 0, 0
                expires = clock() + rule.observation_seconds * 4 + 30
                proof.absent_samples = 0
                with Audit.source(Service.context(record)):
                    while True:
                        Service.check(record)
                        value = Redis.operation(target, proof.redis_key, proof.hash_field)
                        now = clock()
                        if now > expires:
                            IO.fail('Redis清理处理超时，尚未完成连续观察，不能认定为无残留')
                        if deadline is None or (last_sample is not None and now - last_sample > rule.poll_seconds * 2 + 1):
                            deadline, final_samples, proof.absent_samples = now + rule.observation_seconds, 0, 0
                        last_sample = now
                        if value is not None:
                            digest = Redis.digest(value)
                            if proof.value_digest is not None and digest != proof.value_digest:
                                IO.fail('Redis缓存值已变化，与本执行冻结指纹不符，禁止删除')
                            if deletes >= cls.MAX_DELETES:
                                IO.fail('Redis目标在观察期内反复重建，清理未完成')
                            proof.value_digest, proof.delete_requested = digest, True
                            Service.persist(record, proof)
                            Service.check(record)
                            if Redis.operation(target, proof.redis_key, proof.hash_field, expected=value) < 0:
                                IO.fail('Redis条件删除冲突，读取后目标已被修改，未执行删除')
                            deletes += 1
                            deadline, final_samples, proof.absent_samples = clock() + rule.observation_seconds, 0, 0
                        else:
                            proof.absent_samples += 1
                            final_samples = final_samples + 1 if clock() >= deadline else 0
                            if proof.absent_samples >= 2 and final_samples >= 2:
                                proof.verified, proof.verified_at = True, timezone.now().isoformat()
                                Audit.confirm_resource_requests(proof.uncertain_request_ids)
                                Infra.resolve_verified_requests(proof.uncertain_request_ids)
                                Service.persist(record, proof, status=State.CLEANED.value, error_message='')
                                break
                        Service.persist(record, proof)
                        pause(rule.poll_seconds)
            except Exception as error:
                request_id = getattr(error, '_datasource_audit_request_id', None)
                if request_id and request_id not in proof.uncertain_request_ids:
                    proof.uncertain_request_ids.append(request_id)
                message = error.msg if isinstance(error, MangoServerError) else (
                    'Redis清理或回查异常，原目标和指纹已保留，请核查后仅重试清理')
                Service.persist(record, proof, status=State.FAILED.value, error_message=message)
                IO.fail(message)
            finally:
                History.append(Event.SUCCEEDED if record.status == State.CLEANED.value else Event.FAILED,
                    resource=record, message=record.error_message or '', snapshot_digest=History.digest(record.rule))
