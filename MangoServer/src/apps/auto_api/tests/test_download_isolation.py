import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as N
from unittest.mock import Mock, patch

import httpx
from django.test import SimpleTestCase, override_settings

from src.apps.auto_api.schemas.execution import ApiExecutionRequest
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
