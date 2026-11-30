from enum import Enum


class ApiTransientRetryCondition(str, Enum):
    CONNECTION = 'connection'
    TIMEOUT = 'timeout'
    HTTP_500 = 'http_500'
    HTTP_502 = 'http_502'
    HTTP_503 = 'http_503'
    HTTP_504 = 'http_504'
    ASSERTION = 'assertion_failed'

    @classmethod
    def get_option(cls):
        return [
            {'value': cls.CONNECTION.value, 'label': '连接失败／连接中断'},
            {'value': cls.TIMEOUT.value, 'label': '请求超时'},
            {'value': cls.HTTP_500.value, 'label': 'HTTP 500 · 服务内部异常'},
            {'value': cls.HTTP_502.value, 'label': 'HTTP 502 · 网关上游异常'},
            {'value': cls.HTTP_503.value, 'label': 'HTTP 503 · 服务暂不可用'},
            {'value': cls.HTTP_504.value, 'label': 'HTTP 504 · 网关超时'},
            {'value': cls.ASSERTION.value, 'label': '业务断言失败（谨慎选择）'},
        ]

    @classmethod
    def defaults(cls):
        return [item.value for item in (cls.CONNECTION, cls.TIMEOUT, cls.HTTP_502, cls.HTTP_503, cls.HTTP_504)]
