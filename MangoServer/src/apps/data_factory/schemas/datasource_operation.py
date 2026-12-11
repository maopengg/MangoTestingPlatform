"""保存的数据源操作协议；业务JSON不在平台内定义字段。"""
import json
from typing import Any, Literal
from urllib.parse import unquote, urlsplit

from pydantic import Field, field_validator, model_validator

from src.common.schemas import StrictSchema


class ElasticsearchOperation(StrictSchema):
    method: Literal['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS']
    path: str = Field(min_length=1, max_length=8192)
    params: dict[str, Any] = Field(default_factory=dict)
    body: Any = None
    body_format: Literal['json', 'ndjson'] = 'json'

    @field_validator('method', mode='before')
    @classmethod
    def method_upper(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator('path')
    @classmethod
    def relative_path(cls, value):
        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError('path不能包含控制字符')
        path = value.strip()
        decoded = path
        for _ in range(5):
            decoded = unquote(decoded)
        split = urlsplit(decoded)
        if (not path.startswith('/') or decoded.startswith('//') or split.scheme or split.netloc
                or '?' in decoded or '#' in decoded or '\\' in decoded
                or any(ord(char) < 32 or ord(char) == 127 for char in decoded)
                or any(part in ('.', '..') for part in decoded.split('/'))):
            raise ValueError('path必须是数据源下的相对路径，查询参数单独填写')
        return path

    @field_validator('params')
    @classmethod
    def query_values(cls, value):
        for item in value.values():
            values = item if isinstance(item, list) else [item]
            if any(part is not None and type(part) not in (str, int, float, bool) for part in values):
                raise ValueError('查询参数只接受标量或标量数组')
        return value

    @model_validator(mode='after')
    def ndjson_body(self):
        if self.body_format == 'ndjson' and not isinstance(self.body, str):
            raise ValueError('NDJSON请求体必须是文本')
        if self.body_format == 'ndjson':
            for line in self.body.strip().splitlines():
                json.loads(line)
        return self


class RedisOperation(StrictSchema):
    command: str = Field(min_length=1, max_length=128)
    args: list[str | int | float] = Field(default_factory=list)

    @field_validator('command')
    @classmethod
    def command_name(cls, value):
        value = value.strip().upper()
        if not value or any(char.isspace() for char in value):
            raise ValueError('命令名称与参数必须分开填写')
        return value


class SqlOperation(StrictSchema):
    sql: str = Field(min_length=1, max_length=100000)
    parameters: dict[str, Any] = Field(default_factory=dict)
