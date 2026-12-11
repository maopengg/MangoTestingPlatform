import base64
import json
import ssl
from urllib import error, parse, request

from pydantic import ValidationError

from src.apps.data_factory.exceptions import DataFactoryError, DATA_SOURCE_REQUEST_CONFIG_INVALID
from src.apps.data_factory.schemas.datasource_operation import ElasticsearchOperation
from src.apps.data_factory.services.datasource.data_source_error import DataSourceErrorService
from src.apps.data_factory.services.governance.datasource_cost import DatasourceCostService
from src.apps.data_factory.services.protocols.elasticsearch_http import open_elasticsearch_request
from src.apps.test_center.services.datasource.data_source import DataSourceConnectionService
from src.apps.data_factory.enums.audit import DatasourceAuditStageEnum
from src.apps.data_factory.services.sql.sql_execution_audit import SqlExecutionAuditService


class ElasticsearchOperationService:
    @staticmethod
    def normalize(value):
        try:
            return ElasticsearchOperation.model_validate(value, strict=True)
        except ValidationError as caught:
            # 校验错误不回显请求体、凭据或业务参数。
            fields = ', '.join('.'.join(map(str, item['loc'])) or 'request' for item in caught.errors())
            raise DataFactoryError(DATA_SOURCE_REQUEST_CONFIG_INVALID, value=(fields,)) from caught

    @classmethod
    def is_write(cls, value):
        config = cls.normalize(value)
        decoded = config.path
        for _ in range(5):
            decoded = parse.unquote(decoded)
        parts = decoded.rstrip('/').split('/')
        # POST搜索是读取；未知端点保守按写入鉴权，不靠业务JSON推测权限。
        if config.method in ('GET', 'HEAD'):
            return any(part in ('_flush', '_refresh', '_forcemerge', '_close', '_open', '_clear', '_freeze', '_unfreeze', '_reroute', 'clear')
                       for part in parts)
        return not (config.method == 'POST' and (
            parts[-1] in ('_search', '_count', '_mget', '_msearch', '_field_caps', '_search_shards',
                          '_termvectors', '_mtermvectors', '_explain')
            or parts[-2:] == ['_validate', 'query']))

    @classmethod
    @SqlExecutionAuditService.audited(DatasourceAuditStageEnum.ES_REQUEST.value)
    def execute(cls, target, value):
        config = cls.normalize(value)
        options = target.extra_config or {}
        scheme = options.get('scheme', 'http')
        prefix = str(options.get('path_prefix', '') or '').strip('/')
        base = f'{scheme}://{target.host}:{target.port}' + (f'/{prefix}' if prefix else '')
        params = {key: ([str(part).lower() if type(part) is bool else part for part in value]
                        if isinstance(value, list) else str(value).lower() if type(value) is bool else value)
                  for key, value in config.params.items() if value is not None}
        url = base + parse.quote(config.path, safe='/%*,-_:.@')
        if params:
            url += '?' + parse.urlencode(params, doseq=True)
        body = None
        if config.body is not None:
            body = ((config.body.rstrip('\n') + '\n') if config.body_format == 'ndjson'
                    else json.dumps(config.body, ensure_ascii=False, allow_nan=False)).encode('utf-8')
            if len(body) > 100000:
                DatasourceCostService.reject('ES请求体超过100000字节，请缩小单次操作范围', not_sent=True)
        headers = {'Accept': 'application/json', 'Content-Type':
                   'application/x-ndjson' if config.body_format == 'ndjson' else 'application/json'}
        if target.user or target.password:
            credential = base64.b64encode(f'{target.user}:{target.password}'.encode()).decode('ascii')
            headers['Authorization'] = f'Basic {credential}'
        context = ssl._create_unverified_context() if scheme == 'https' and options.get('verify_certs') is False else None
        timeout = DataSourceConnectionService.timeout_seconds()
        try:
            with open_elasticsearch_request(request.Request(url, data=body, headers=headers, method=config.method),
                                            timeout=timeout, target=target, context=context) as response:
                raw = response.read(1048577)
                if len(raw) > 1048576:
                    DatasourceCostService.reject('ES响应超过1048576字节，本次不返回截断结果')
                result = json.loads(raw.decode('utf-8')) if raw else None
                status = response.status
        except error.HTTPError as caught:
            DataSourceErrorService.raise_elasticsearch_http_error(target, caught)
        except (error.URLError, TimeoutError, ValueError, OSError) as caught:
            DataSourceErrorService.raise_elasticsearch_transport_error(target, caught, timeout=timeout)
        if isinstance(result, dict) and (result.get('timed_out') is True or result.get('errors') is True or
                isinstance(result.get('_shards'), dict) and result['_shards'].get('failed', 0)):
            from src.apps.data_factory.exceptions import DATA_SOURCE_FAILED_CODE_FAILED
            raise DataFactoryError(DATA_SOURCE_FAILED_CODE_FAILED, value=('ES返回超时、失败分片或批量子项错误；操作已发送，请核查原结果，不要盲目重放写入',))
        hit_container = result.get('hits') if isinstance(result, dict) else None
        hits = hit_container.get('hits', []) if isinstance(hit_container, dict) else []
        rows = hits if isinstance(hits, list) and hits else ([result] if isinstance(result, dict) else [])
        return {'type': 'elasticsearch', 'request_format': True, 'execution_type': 'write' if cls.is_write(value) else 'query',
                'http_status': status, 'result': result, 'rows': rows, 'row_count': len(rows),
                'affected_rows': int(isinstance(result, dict) and result.get('result') in ('created', 'updated', 'deleted'))}
