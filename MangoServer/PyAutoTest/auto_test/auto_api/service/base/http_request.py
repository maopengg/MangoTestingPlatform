# -*- coding: utf-8 -*-
# @Project: MangoActuator
# @Description: 封装请求
# @Time   : 2022-11-04 22:05
# @Author : 毛鹏
import logging

import requests
import time
from requests import RequestException

from PyAutoTest.exceptions.api_exception import AgentError, UnknownError
from PyAutoTest.models.apimodel import RequestDataModel, ResponseDataModel
from PyAutoTest.tools.view_utils.error_msg import ERROR_MSG_0001, ERROR_MSG_0002

log = logging.getLogger('api')


class HTTPRequest:

    @classmethod
    def http(cls, request_data: RequestDataModel) -> ResponseDataModel:
        s = time.time()
        # if "/dev-api/business/workFlowInfo/remove" in request_data.url:
        #     print(request_data.dict())
        try:
            response = requests.request(
                method=request_data.method,
                url=request_data.url,
                headers=request_data.headers,
                params=request_data.params,
                data=request_data.data,
                json=request_data.json_data,
                files=request_data.file
            )
            end = time.time() - s
        except requests.exceptions.ProxyError:
            raise AgentError(*ERROR_MSG_0001)
        except RequestException as e:
            log.error(f'请求发生未知错误，请联系管理员检查！错误数据：{request_data.dict()}，报错内容：{e}')
            raise UnknownError(*ERROR_MSG_0002)
        try:
            response_json = response.json()
        except Exception:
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
