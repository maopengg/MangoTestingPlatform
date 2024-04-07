# -*- coding: utf-8 -*-
# @Project: MangoActuator
# @Description: 封装请求
# @Time   : 2022-11-04 22:05
# @Author : 毛鹏
import logging

import requests
import time
from requests import Response
from requests.exceptions import *

from PyAutoTest.auto_test.auto_system.service.cache_data_value import CacheDataValue
from PyAutoTest.enums.system_enum import CacheDataKeyEnum
from PyAutoTest.exceptions.api_exception import AgentError, UnknownError
from PyAutoTest.models.apimodel import RequestDataModel, ResponseDataModel
from PyAutoTest.tools.view.error_msg import *

log = logging.getLogger('api')


class HTTPRequest:

    def __init__(self):
        self.timeout = CacheDataValue.get_cache_value(CacheDataKeyEnum.API_TIMEOUT.name)
        # pass

    def http(self, request_data: RequestDataModel) -> ResponseDataModel:
        s = time.time()
        try:
            response = requests.request(
                method=request_data.method,
                url=request_data.url,
                headers=request_data.headers,
                params=request_data.params,
                data=request_data.data,
                json=request_data.json_data,
                files=request_data.file,
                timeout=int(self.timeout)
            )
            end = time.time() - s
        except ProxyError:
            raise AgentError(*ERROR_MSG_0001)
        except SSLError:
            raise AgentError(*ERROR_MSG_0001)
        except Timeout:
            raise UnknownError(*ERROR_MSG_0037)
        except RequestException as error:
            log.error(f'接口请求时发生未知错误，错误数据：{request_data.dict()}，报错内容：{error}')
            raise UnknownError(*ERROR_MSG_0002)
        try:
            response_json = response.json()
        except JSONDecodeError:
            response_json = None
        return ResponseDataModel(
            url=response.url,
            method=request_data.method,
            headers=request_data.headers,
            params=request_data.params,
            data=request_data.data,
            json_data=request_data.json_data,
            file=str(request_data.file),
            status_code=response.status_code,
            response_time=end,
            response_headers=response.headers,
            response_json=response_json,
            response_text=response.text
        )

    @classmethod
    def test_http(cls, request_data: RequestDataModel) -> Response:
        s = time.time()
        print(request_data.model_dump_json())
        response = requests.request(
            method=request_data.method,
            url=request_data.url,
            headers=request_data.headers,
            params=request_data.params,
            data=request_data.data,
            json=request_data.json_data,
            files=request_data.file,
            timeout=int(30)
        )
        end = time.time() - s
        return response
