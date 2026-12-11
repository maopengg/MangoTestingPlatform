import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as N
from unittest.mock import Mock, patch

import httpx
from django.test import SimpleTestCase, override_settings

from src.apps.auto_api.schemas.execution import ApiExecutionRequest, ApiExecutionResponse
from src.apps.auto_api.services.protocols.downloads import ApiDownloadScope
from src.apps.auto_api.services.protocols.http_sse import HttpSseProtocolClient
from src.apps.auto_api.services.execution.base.case_parameter import CaseParameter


class DownloadIsolationTests(SimpleTestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix='mango-download-test-')
        self.addCleanup(directory.cleanup)
        setting = override_settings(DOWNLOAD_DIR=directory.name)
        setting.enable()
        self.addCleanup(setting.disable)

    def test_download_filename_uses_disposition_or_mime_without_path_traversal(self):
        self.assertEqual(ApiDownloadScope.response_filename('https://example.com/download', {
            'Content-Disposition': "attachment; filename*=UTF-8''template%20test.xlsx"}), 'template test.xlsx')
        self.assertEqual(ApiDownloadScope.response_filename('https://example.com/download', {
            'Content-Type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}), 'download.xlsx')
        self.assertEqual(ApiDownloadScope.response_filename('https://example.com/download', {
            'Content-Disposition': 'attachment; filename="../../template.xlsx"'}), 'template.xlsx')
        self.assertEqual(ApiDownloadScope.response_filename('https://example.com/file.pdf?key=value', {}), 'file.pdf')

    def test_same_basename_http_responses_are_isolated_and_one_cleanup_cannot_remove_another(self):
        scopes = [ApiDownloadScope(), ApiDownloadScope()]
        self.addCleanup(scopes[0].close)
        self.addCleanup(scopes[1].close)
        def download(index):
            request = ApiExecutionRequest(method='GET', url='https://example.com/template', posterior_file='file')
            prepared = N(request_body=None, request_files=None, content_type=None)
            response = httpx.Response(200, content=(b'PK_A' if index == 0 else b'PK_B'),
                                      request=httpx.Request('GET', request.url))
            return HttpSseProtocolClient(test_data=Mock(), timeout=5, download_scope=scopes[index])._build_http_response(
                request, prepared, response, 0.1).text
        with ThreadPoolExecutor(max_workers=2) as executor:
            first, second = list(executor.map(download, (0, 1)))
        self.assertNotEqual(first, second)
        self.assertEqual(Path(first).read_bytes(), b'PK_A')
        self.assertEqual(Path(second).read_bytes(), b'PK_B')
        self.assertEqual(ApiDownloadScope.recover_abandoned(force=True), 0)
        scopes[0].close()
        self.assertFalse(Path(first).exists())
        self.assertEqual(Path(second).read_bytes(), b'PK_B')
        scopes[1].close()
        self.assertFalse(Path(second).exists())

    def test_url_download_uses_scope_and_closes_stream(self):
        scope = ApiDownloadScope()
        self.addCleanup(scope.close)
        setup = N(downloads=lambda: scope, test_data=Mock())
        setup.test_data.replace.side_effect = lambda value: value
        runtime = N(test_setup=setup)
        response = Mock()
        response.iter_content.return_value = [b'PDF_A', b'_END']
        with patch('src.apps.auto_api.services.execution.base.case_parameter.requests.get', return_value=response):
            CaseParameter._CaseParameter__posterior_file(runtime, [{'key': 'file', 'value': 'https://example.com/a/file.pdf'}])
        path = setup.test_data.set_cache.call_args.args[1]
        self.assertEqual(Path(path).read_bytes(), b'PDF_A_END')
        response.close.assert_called_once()
        scope.close()
        self.assertFalse(Path(path).exists())

    def test_download_forwards_request_identity_only_to_same_origin_without_redirects(self):
        for target, forwards in [('https://example.com/file.pdf', True),
                                 ('https://example.net/file.pdf', False),
                                 ('http://example.com/file.pdf', False),
                                 ('https://example.com:444/file.pdf', False)]:
            with self.subTest(target=target):
                scope = ApiDownloadScope()
                self.addCleanup(scope.close)
                data = Mock()
                data.replace.side_effect = lambda value: value
                runtime = N(test_setup=N(downloads=lambda: scope, test_data=data))
                response = Mock(status_code=200)
                response.iter_content.return_value = [b'PDF']
                source = ApiExecutionResponse(code=200, time=0, headers={}, url='https://example.com:443/source',
                    request_headers={'Authorization': 'test-only', 'Cookie': 'session=test-only',
                                     'Content-Length': '10', 'Host': 'example.com'})
                with patch('src.apps.auto_api.services.execution.base.case_parameter.requests.get', return_value=response) as get:
                    CaseParameter._CaseParameter__posterior_file(runtime, [{'key': 'file', 'value': target}], source)
                options = get.call_args.kwargs
                if forwards:
                    self.assertEqual(options['headers'], {'Authorization': 'test-only', 'Cookie': 'session=test-only'})
                    self.assertFalse(options['allow_redirects'])
                else:
                    self.assertNotIn('headers', options)
                response.close.assert_called_once()
    def test_url_download_expands_url_and_cache_key_without_mutating_configuration(self):
        scope = ApiDownloadScope()
        self.addCleanup(scope.close)
        setup = N(downloads=lambda: scope, test_data=Mock())
        replacements = {
            '${{base_url}}/files/result.pdf?run=${{run_id}}': 'https://example.com/files/result.pdf?run=run-1',
            '${{file_key}}': 'downloaded_file',
        }
        setup.test_data.replace.side_effect = replacements.__getitem__
        configuration = [{'key': '${{file_key}}', 'value': '${{base_url}}/files/result.pdf?run=${{run_id}}'}]
        response = Mock()
        response.iter_content.return_value = [b'PDF']
        with patch('src.apps.auto_api.services.execution.base.case_parameter.requests.get', return_value=response) as get:
            CaseParameter._CaseParameter__posterior_file(N(test_setup=setup), configuration)
        get.assert_called_once_with('https://example.com/files/result.pdf?run=run-1', stream=True,
                                    timeout=30, proxies={'http': None, 'https': None})
        key, path = setup.test_data.set_cache.call_args.args
        self.assertEqual(key, 'downloaded_file')
        self.assertEqual(Path(path).read_bytes(), b'PDF')
        self.assertEqual(configuration[0]['value'], '${{base_url}}/files/result.pdf?run=${{run_id}}')
        response.close.assert_called_once()

    def test_authenticated_download_redirect_is_closed_without_caching_content(self):
        from src.apps.auto_api.exceptions import AutoApiError
        scope = ApiDownloadScope()
        self.addCleanup(scope.close)
        data = Mock()
        data.replace.side_effect = lambda value: value
        response = Mock(status_code=302)
        source = ApiExecutionResponse(code=200, time=0, headers={}, url='https://example.com/source',
                                      request_headers={'Authorization': 'test-only'})
        with patch('src.apps.auto_api.services.execution.base.case_parameter.requests.get', return_value=response):
            with self.assertRaises(AutoApiError):
                CaseParameter._CaseParameter__posterior_file(
                    N(test_setup=N(downloads=lambda: scope, test_data=data)),
                    [{'key': 'file', 'value': 'https://example.com/download'}], source)
        response.close.assert_called_once()
        data.set_cache.assert_not_called()
        self.assertEqual(scope.artifacts, [])

    def test_stream_failure_removes_partial_file_and_releases_owner(self):
        scope = ApiDownloadScope()
        def chunks():
            yield b'partial'
            raise OSError('AUTO_READ_FAILED')
        with self.assertRaises(OSError):
            scope.save(chunks(), 'file.pdf')
        self.assertEqual(scope.artifacts, [])
        self.assertFalse(list(scope.root().glob('request-*')))

    def test_assertion_failure_still_closes_download_scope(self):
        from src.apps.auto_api.tests import test_api_case_recovery as fixtures
        helper = fixtures.ApiCaseRecoveryTests('test_success_runs_recovery_only_after_main')
        runtime = helper.lifecycle_runtime([helper.step(1), helper.step(2, True)], {1: RuntimeError('AUTO_ASSERT')})
        scope = ApiDownloadScope()
        path = scope.save([b'owned'], 'result.bin')
        runtime.test_setup.close_downloads = scope.close
        runtime.test_case()
        self.assertFalse(Path(path).exists())

    def test_process_interruption_is_recovered_only_after_lock_owner_exits(self):
        code = '''
import os, sys
from django.conf import settings
settings.configure(DOWNLOAD_DIR=sys.argv[1])
from src.apps.auto_api.services.protocols.downloads import ApiDownloadScope
scope = ApiDownloadScope()
print(scope.save([b"AUTO_PROCESS_PAYLOAD"], "result.pdf"), flush=True)
sys.stdin.read(1)
os._exit(0)
'''
        from django.conf import settings
        child = subprocess.Popen([sys.executable, '-c', code, str(settings.DOWNLOAD_DIR)],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            path = child.stdout.readline().strip()
            self.assertTrue(path)
            self.assertTrue(Path(path).exists())
            self.assertEqual(ApiDownloadScope.recover_abandoned(force=True), 0)
            child.communicate(input='x', timeout=10)
            self.assertEqual(child.returncode, 0)
            self.assertEqual(ApiDownloadScope.recover_abandoned(force=True), 1)
            self.assertFalse(Path(path).exists())
        finally:
            if child.poll() is None:
                child.kill()
                child.communicate(timeout=10)
