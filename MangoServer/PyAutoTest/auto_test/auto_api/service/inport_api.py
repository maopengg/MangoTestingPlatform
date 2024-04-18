# -*- coding: utf-8 -*-
# @Project: auto_test
# @Description: 
# @Time   : 2024-04-18 16:29
# @Author : 毛鹏
from urllib.parse import urlparse, parse_qs

import uncurl
from uncurl.api import ParsedContext


class ImportApi:
    def curl_import(self, curl_command: str):
        try:
            print(uncurl.parse(curl_command))
        except Exception as error:
            print(error)
        r: ParsedContext = uncurl.parse_context(curl_command)
        host, path, query_params = self.url(r.url)
        from PyAutoTest.auto_test.auto_api.views.api_info import ApiInfoCRUD
        return ApiInfoCRUD.inside_post({
            'url': path,
            'method': r.method,
            'header': dict(r.headers),
            'params': query_params,
            'data': None,
            'json': r.data
        })

    @classmethod
    def url(cls, url: str) -> tuple[str, str, None | dict]:
        parsed_url = urlparse(url)
        host = parsed_url.netloc
        path = parsed_url.path
        if parsed_url.query:
            query_params = parse_qs(parsed_url.query)
            query_params = {key: value[0] for key, value in query_params.items()}
        else:
            query_params = None
        return host, path, query_params
