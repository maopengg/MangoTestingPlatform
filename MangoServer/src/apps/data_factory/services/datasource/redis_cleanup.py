"""仅供已核验所有权的结构化资源清理使用，不暴露调用方Redis脚本或通用写命令。"""
import hashlib

from src.apps.data_factory.enums.audit import DatasourceAuditStageEnum
from src.apps.data_factory.services.sql.sql_execution_audit import SqlExecutionAuditService as Audit
from src.apps.data_factory.services.pool.protocol_pool import ProtocolPoolRegistry
from src.apps.test_center.services.datasource.data_source import DataSourceConnectionService


class RedisCleanupDatasourceService:
    COMPARE_DELETE = """local value
if ARGV[2] == 'hash' then
    value = redis.call('HGET', KEYS[1], ARGV[3])
else
    value = redis.call('GET', KEYS[1])
end
if not value then return 0 end
if value ~= ARGV[1] then return -1 end
if ARGV[2] == 'hash' then return redis.call('HDEL', KEYS[1], ARGV[3]) end
return redis.call('DEL', KEYS[1])
"""

    @staticmethod
    def digest(value):
        return hashlib.sha256(value).hexdigest()

    @classmethod
    def operation(cls, target, key, field=None, *, expected=None):
        def factory(size):
            import redis
            from src.apps.data_factory.services.protocols.redis_protocol import BoundedRedisParser
            pool = redis.BlockingConnectionPool(
                connection_class=redis.SSLConnection if target.extra_config.get('ssl') else redis.Connection,
                host=target.host, port=target.port, username=target.user or None,
                password=target.password or None, db=target.redis_db,
                max_connections=size, timeout=DataSourceConnectionService.timeout_seconds(),
                socket_timeout=DataSourceConnectionService.timeout_seconds(),
                socket_connect_timeout=DataSourceConnectionService.timeout_seconds(),
                decode_responses=False, retry_on_timeout=False, parser_class=BoundedRedisParser)
            return redis.Redis.from_pool(pool)

        def execute():
            with ProtocolPoolRegistry.borrow(target, 'redis-cleanup', factory) as client:
                if expected is None:
                    return client.get(key) if field is None else client.hget(key, field)
                return client.eval(cls.COMPARE_DELETE, 1, key, expected,
                                   'string' if field is None else 'hash', field or '')

        # 审计不保存缓存原值（可能是下载令牌），连key/field也只在操作审计中保存指纹。
        operation = {'operation': ('conditional_hdel' if field is not None else 'conditional_del')
                     if expected is not None else ('hget' if field is not None else 'get'),
                     'key_digest': cls.digest(key.encode()),
                     'field_digest': cls.digest(field.encode()) if field is not None else None}
        def summary(value):
            if expected is not None:
                return {'deleted': value} if value >= 0 else {'deleted': 0, 'conflict': True}
            return {'exists': value is not None, 'value_digest': cls.digest(value) if value is not None else None}
        return Audit.call(target, operation, execute, stage=DatasourceAuditStageEnum.EXTERNAL_CLEANUP.value,
                          result_summary=summary, independent=True)
