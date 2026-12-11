import io
import json
from contextlib import contextmanager
from types import SimpleNamespace as N
from unittest.mock import MagicMock, Mock, patch
from urllib.error import HTTPError

from django.test import SimpleTestCase

from src.apps.data_factory.exceptions import DataFactoryError, DATA_SOURCE_DATA_SOURCE_PERMISSION_WRITE_BINDING_INVALID
from src.apps.data_factory.services.datasource.elasticsearch_operation import ElasticsearchOperationService as ES
from src.apps.data_factory.services.datasource.data_source_execution import DataSourceExecutionService as Execute
from src.apps.data_factory.services.datasource.data_source_query import DataFactoryDatasourceQuery as Query
from src.apps.data_factory.services.governance.datasource_cost import DatasourceCostService as Cost


class CustomDatasourceOperationTests(SimpleTestCase):
    def setUp(self):
        self.target = N(id=1, db_type=20, host='es.example.com', port=9200, user='AUTO_USER',
                        password='AUTO_SECRET', extra_config={'path_prefix': 'gateway'})
        self.requests = []
        self.result = {'result': 'deleted'}
        @contextmanager
        def opened(request, **kwargs):
            self.requests.append(request)
            yield N(status=200, read=lambda _: json.dumps(self.result).encode())
        self.open = patch('src.apps.data_factory.services.datasource.elasticsearch_operation.open_elasticsearch_request', opened)
        self.open.start(); self.addCleanup(self.open.stop)
        for method in ('start', 'finish_success', 'finish_failure'):
            guard = patch('src.apps.data_factory.services.sql.sql_execution_audit.SqlExecutionAuditService.' + method)
            guard.start(); self.addCleanup(guard.stop)

    def test_delete_uses_exact_path_params_and_no_body(self):
        result = ES.execute(self.target, {'method': 'DELETE', 'path': '/example/_doc/123',
            'params': {'if_seq_no': 2, 'if_primary_term': 3, 'refresh': True}})
        request = self.requests[0]
        self.assertEqual(request.get_method(), 'DELETE')
        self.assertEqual(request.full_url, 'http://es.example.com:9200/gateway/example/_doc/123?if_seq_no=2&if_primary_term=3&refresh=true')
        self.assertIsNone(request.data)
        self.assertEqual(result['execution_type'], 'write')
        self.assertEqual(result['affected_rows'], 1)

    def test_arbitrary_business_body_is_not_rewritten_or_paginated(self):
        body = {'custom_business': {'some_field': [1, 'two']}, 'size': 9999}
        ES.execute(self.target, {'method': 'POST', 'path': '/example/_search', 'body': body})
        self.assertEqual(json.loads(self.requests[0].data), body)
        self.assertFalse(Execute.is_write_operation(20, {'method': 'POST', 'path': '/example/_search'}))

    def test_ndjson_is_sent_with_final_newline_and_correct_content_type(self):
        ES.execute(self.target, {'method': 'POST', 'path': '/_bulk', 'body_format': 'ndjson',
            'body': '{"delete":{"_index":"example","_id":"1"}}'})
        self.assertTrue(self.requests[0].data.endswith(b'\n'))
        self.assertEqual(self.requests[0].get_header('Content-type'), 'application/x-ndjson')

    def test_new_writes_and_unknown_endpoints_require_write_permission(self):
        for method, path in [('DELETE', '/example/_doc/1'), ('PUT', '/example/_doc/1'),
                             ('POST', '/example/_update_by_query'), ('POST', '/example/_delete_by_query'),
                             ('GET', '/example/_refresh'), ('GET', '/example/%255frefresh')]:
            self.assertTrue(Execute.is_write_operation(20, {'method': method, 'path': path}))

    def test_read_methods_and_post_search_are_not_writes(self):
        for method, path in [('GET', '/example/_doc/1'), ('HEAD', '/example'), ('POST', '/example/_count')]:
            self.assertFalse(Execute.is_write_operation(20, {'method': method, 'path': path}))

    def test_custom_delete_cannot_bypass_environment_write_permission(self):
        binding = N(database=N(db_type=20))
        with patch('src.apps.data_factory.services.datasource.data_source_execution.DataFactoryDatasourceResolver.resolve_binding_by_env', return_value=binding), \
                patch('src.apps.data_factory.services.datasource.data_source_execution.DataFactoryDatasourceResolver.require_binding_permission',
                      side_effect=DataFactoryError(DATA_SOURCE_DATA_SOURCE_PERMISSION_WRITE_BINDING_INVALID)) as permission, \
                self.assertRaises(DataFactoryError):
            Execute.execute(datasource_alias_id=1, project_product_id=3, test_env=0,
                            operation_config={'method': 'DELETE', 'path': '/example/_doc/1'})
        permission.assert_called_once_with(binding, write=True)
        self.assertEqual(self.requests, [])

    def test_path_cannot_change_host_escape_prefix_or_smuggle_query(self):
        for path in ('https://example.org', '//example.org', '/%2fexample.org', '/../_cluster',
                     '/%252e%252e/_cluster', '/example?x=1', '/example#fragment', '/example\\x', '/example\n'):
            with self.subTest(path=path), self.assertRaises(DataFactoryError):
                ES.normalize({'method': 'GET', 'path': path})
        self.assertFalse(self.requests)

    def test_query_parameters_allow_scalar_arrays_but_not_nested_objects(self):
        ES.execute(self.target, {'method': 'GET', 'path': '/example/_search', 'params': {'routing': ['A', 'B']}})
        self.assertTrue(self.requests[0].full_url.endswith('?routing=A&routing=B'))
        with self.assertRaises(DataFactoryError):
            ES.normalize({'method': 'GET', 'path': '/example', 'params': {'bad': {'nested': 1}}})

    def test_legacy_search_keeps_original_adapter(self):
        with patch.object(Query, 'query_elasticsearch', return_value={'result': {'hits': {'hits': []}}}) as query:
            Execute.execute_elasticsearch(self.target, {'index': 'example', 'query': {'match_all': {}}})
        query.assert_called_once_with(self.target, 'example', {'match_all': {}})

    def test_redis_structured_args_do_not_split_spaces_or_json_and_preserve_types(self):
        config = {'command': 'hset', 'args': ['example:key', 'field', '{"name":"A B"}', 2128446443109740607]}
        self.assertEqual(Query.redis_parts(config), ['HSET', *config['args']])
        with patch.object(Query, '_execute_redis', return_value={'result': 1}) as execute:
            Query.execute_redis(self.target, config, allow_query=True, allow_write=True)
        self.assertEqual(execute.call_args.args[2], ['HSET', *config['args']])
        self.assertTrue(Execute.is_write_operation(10, config))

    def test_redis_server_interprets_new_commands_but_shared_connection_controls_stay_blocked(self):
        Cost.redis(['JSON.SET', 'example:key', '$', '{"name":"A B"}'])
        for command in ('MULTI', 'SUBSCRIBE', 'AUTH', 'SELECT', 'HELLO', 'BLMPOP', 'WAIT'):
            with self.assertRaises(DataFactoryError):
                Cost.redis([command])
        with self.assertRaises(DataFactoryError):
            Cost.redis(['XREAD', 'BLOCK', 0, 'STREAMS', 'example:stream', '$'])
        for command in ('FLUSHDB', 'EVAL', 'CONFIG'):
            with self.assertRaises(DataFactoryError):
                Query.execute_redis(self.target, {'command': command, 'args': []}, allow_query=True, allow_write=True)

    def test_sql_parameters_reach_sqlalchemy_without_text_interpolation(self):
        engine = MagicMock(); connection = engine.connect.return_value.__enter__.return_value
        connection.execution_options.return_value = connection
        connection.execute.return_value.returns_rows = False
        connection.execute.return_value.rowcount = 0
        with patch('src.apps.data_factory.services.datasource.data_source_execution.DataFactoryDatasource.create_engine', return_value=engine):
            Execute.execute_sql(self.target, {'sql': 'SELECT :name', 'parameters': {'name': 'AUTO_VALUE'}}, is_write=False)
        self.assertEqual(str(connection.execute.call_args.args[0]), 'SELECT :name')
        self.assertEqual(connection.execute.call_args.args[1], {'name': 'AUTO_VALUE'})

    def test_connection_and_http_failure_do_not_become_success(self):
        for exception in (TimeoutError('AUTO_TIMEOUT'), HTTPError('http://es.example.com', 409, 'conflict', {}, io.BytesIO(b'{}'))):
            with patch('src.apps.data_factory.services.datasource.elasticsearch_operation.open_elasticsearch_request', side_effect=exception), \
                    self.assertRaises(DataFactoryError):
                ES.execute(self.target, {'method': 'DELETE', 'path': '/example/_doc/1'})

    def test_partial_search_response_is_not_reported_complete(self):
        self.result = {'timed_out': True, 'hits': {'hits': []}}
        with self.assertRaises(DataFactoryError):
            ES.execute(self.target, {'method': 'POST', 'path': '/example/_search'})

    def test_bulk_item_errors_do_not_become_success(self):
        self.result = {'errors': True, 'items': [{'index': {'status': 409}}]}
        with self.assertRaises(DataFactoryError):
            ES.execute(self.target, {'method': 'POST', 'path': '/_bulk', 'body_format': 'ndjson',
                                    'body': '{"delete":{"_index":"example","_id":"1"}}'})

    def test_new_request_cache_preserves_full_response_and_version(self):
        self.result = {'_source': {'name': 'AUTO'}, '_seq_no': 123, '_primary_term': 7}
        result = ES.execute(self.target, {'method': 'GET', 'path': '/example/_doc/1'})
        result['datasource_type'] = 20
        self.assertEqual(Execute.cache_record('es_response', result), {'es_response': self.result})

    def test_invalid_ndjson_is_rejected_before_sending(self):
        with self.assertRaises(DataFactoryError):
            ES.execute(self.target, {'method': 'POST', 'path': '/_bulk', 'body_format': 'ndjson', 'body': '{bad'})
        self.assertEqual(self.requests, [])
