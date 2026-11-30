from enum import Enum


class ApiDefaultAssertionCheck(str, Enum):
    HTTP_STATUS = 'http_status'
    GRAPHQL_ERRORS = 'graphql_errors'
    JSON_RPC_ERROR = 'json_rpc_error'
    XML_FAULT = 'xml_fault'
    MCP_RESULT = 'mcp_result'
    GRPC_STATUS = 'grpc_status'
    WEBSOCKET_CLOSE = 'websocket_close'
    WEBSOCKET_HANDSHAKE = 'websocket_handshake'

    @classmethod
    def get_option(cls):
        return [
            {'value': cls.HTTP_STATUS.value, 'label': 'HTTP / SSE 等 · 状态码为 2xx'},
            {'value': cls.GRAPHQL_ERRORS.value, 'label': 'GraphQL · errors 为空'},
            {'value': cls.JSON_RPC_ERROR.value, 'label': 'JSON-RPC · error 为空'},
            {'value': cls.XML_FAULT.value, 'label': 'SOAP / XML-RPC · 不含 Fault'},
            {'value': cls.MCP_RESULT.value, 'label': 'MCP · isError 不为 true'},
            {'value': cls.GRPC_STATUS.value, 'label': 'gRPC · 状态为 OK'},
            {'value': cls.WEBSOCKET_CLOSE.value, 'label': 'WebSocket · 正常关闭（1000 / 1001）'},
            {'value': cls.WEBSOCKET_HANDSHAKE.value, 'label': 'WebSocket · 握手及协议状态正常'},
        ]

    @classmethod
    def defaults(cls):
        return [item.value for item in cls]
