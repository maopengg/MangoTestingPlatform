"""Result file identification remains readable without widening allowed origins."""
from io import BytesIO

from corsheaders.middleware import CorsMiddleware
from django.conf import settings
from django.http import FileResponse
from django.test import RequestFactory, SimpleTestCase, override_settings


class ResultCorsHeadersTests(SimpleTestCase):
    @override_settings(CORS_ALLOW_ALL_ORIGINS=False, CORS_ORIGIN_ALLOW_ALL=False,
                       CORS_ALLOWED_ORIGINS=['https://console.example.com'],
                       CORS_ORIGIN_WHITELIST=[])
    def test_result_disposition_is_exposed_only_to_allowed_origins(self):
        self.assertIn('Content-Disposition', settings.CORS_EXPOSE_HEADERS)

        def result_file(request):
            response = FileResponse(BytesIO(b'[]'), content_type='application/json')
            response['Content-Disposition'] = 'inline; filename="result.json"'
            return response

        middleware = CorsMiddleware(result_file)
        for origin, allowed in [('https://console.example.com', True),
                                ('https://untrusted.example.org', False)]:
            with self.subTest(origin=origin):
                request = RequestFactory().get('/api/system/execution/result/content',
                                              HTTP_ORIGIN=origin)
                response = middleware(request)
                try:
                    self.assertEqual(response.status_code, 200)
                    if allowed:
                        self.assertEqual(response['Access-Control-Allow-Origin'], origin)
                        exposed = {item.strip().lower() for item in
                                   response['Access-Control-Expose-Headers'].split(',')}
                        self.assertIn('content-disposition', exposed)
                    else:
                        self.assertNotIn('Access-Control-Allow-Origin', response)
                        self.assertNotIn('Access-Control-Expose-Headers', response)
                finally:
                    response.close()
