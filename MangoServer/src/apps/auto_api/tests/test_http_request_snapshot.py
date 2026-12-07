import time
from unittest.mock import patch

import httpx
from django.test import SimpleTestCase

from src.apps.auto_api.schemas.execution import ApiExecutionRequest
from src.apps.auto_api.services.execution.base.api_base_test_setup.request_body import prepare_json_body
from src.apps.auto_api.services.protocols.http_sse import HttpSseProtocolClient
from src.common.testing import ObtainTestData


class HttpRequestSnapshotTests(SimpleTestCase):
    def test_http_and_sse_preserve_actual_request_method(self):
        client_type = httpx.Client
        for protocol in ('http', 'sse'):
            with self.subTest(protocol=protocol):
                transport = httpx.MockTransport(lambda request: httpx.Response(
                    200, content=b'data: {"ok":true}\n\n' if protocol == 'sse' else b'{}',
                    headers={'content-type': 'text/event-stream' if protocol == 'sse' else 'application/json'},
                    request=request,
                ))
                with patch('src.apps.auto_api.services.protocols.http_sse.httpx.Client',
                           side_effect=lambda **kwargs: client_type(transport=transport, **kwargs)):
                    cache = ObtainTestData()
                    request = ApiExecutionRequest(method='POST', url='https://example.com/query',
                                                  protocol_type=protocol, body_type='json')
                    body = prepare_json_body({'body': {'value': 0}}, cache, 'json')
                    result = HttpSseProtocolClient(test_data=cache, timeout=10).request(request, body, time.time())
                self.assertEqual(result.request_method, 'POST')
                self.assertEqual(result.model_dump()['request_method'], 'POST')
                self.assertEqual(result.request_body, {'value': 0})
