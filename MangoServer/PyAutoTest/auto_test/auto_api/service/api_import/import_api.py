# -*- coding: utf-8 -*-
# @Project: auto_test
# @Description: 
# @Time   : 2024-04-18 16:29
# @Author : 毛鹏
import io
import json
import re
import urllib
from urllib.parse import urlparse, parse_qs

from PyAutoTest.enums.api_enum import MethodEnum


class ImportApi:

    @classmethod
    def curl_import(cls, data: dict):
        from PyAutoTest.auto_test.auto_api.views.api_info import ApiInfoCRUD
        host, path, query_params = cls.url(data['curl'].get('url'))
        _data = None
        _json = None
        if 'from-data' in data['curl'].get('data'):
            _data = data['curl'].get('data')
            _data = _data[2:]
            _data = _data[:-1]
        else:
            _data = data['curl'].get('data')
            _data = _data[2:]
            _data = _data[:-1]
        return ApiInfoCRUD.inside_post({
            'project_product': data['project_product'],
            'module': data['module'],
            'type': data['type'],
            'name': data['name'],
            'client': data['client'],
            'url': path,
            'method': MethodEnum.get_key(data['curl'].get('method')),
            'header': data['curl'].get('header'),
            'params': query_params,
            'data': _data,
            'json': _json
        })

    @classmethod
    def curl_import_(cls, data: dict):
        fetch_string = data.get('data')
        url = re.search(r'fetch\("(.*?)"', fetch_string).group(1)
        # headers = json.loads(re.search(r'"headers":\s*({.*?})', fetch_string, re.DOTALL).group(1))
        body_match = re.search(r'"body":\s*(.*?)(,|\n|\r)', fetch_string, re.DOTALL)
        print(body_match.group(1))
        print(type(body_match))
        body = json.loads(body_match.group(1)) if body_match else None
        method = re.search(r'"method":\s*"(.*?)"', fetch_string).group(1)

        # 提取请求头字符串
        headers_match = re.search(r'"headers":\s*({.*?})', fetch_string, re.DOTALL)
        headers_str = headers_match.group(1) if headers_match else None

        # 将请求头字符串转换为字典
        headers = {}
        if headers_str:
            header_pairs = re.findall(r'"(.*?)":\s*"(.*?)"', headers_str)
            headers = {key: value for key, value in header_pairs}

        host, path, query_params = cls.url(url)
        from PyAutoTest.auto_test.auto_api.views.api_info import ApiInfoCRUD
        return ApiInfoCRUD.inside_post({
            'project': data.get('project'),
            'type': data.get('type'),
            'module': data.get('module'),
            'name': data.get('name'),
            'client': data.get('client'),
            'url': path,
            'method': MethodEnum.get_key(method),
            'header': headers,
            'params': query_params,
            'data': None,
            'json': body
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

    @classmethod
    def from_data(cls, data:str=None):
        data = '''
        ------WebKitFormBoundaryL30SdvU0YozVLK4A
        Content-Disposition: form-data; name="username"

        demo@example.com
        ------WebKitFormBoundaryL30SdvU0YozVLK4A
        Content-Disposition: form-data; name="password"

        dc483e80a7a0bd9ef71d8cf973673924
        ------WebKitFormBoundaryL30SdvU0YozVLK4A--
        '''

        # 使用io.StringIO将字符串转换为类文件对象
        file_obj = io.StringIO(data)

        fields = {}
        while True:
            # 读取分隔符
            line = file_obj.readline().strip()
            if not line:
                break

            # 读取字段名称
            name = urllib.parse.parse_qs(line)['name'][0]

            # 读取字段值
            file_obj.readline()  # 读取空行
            value = file_obj.readline().strip()
            fields[name] = value

        print(fields)
