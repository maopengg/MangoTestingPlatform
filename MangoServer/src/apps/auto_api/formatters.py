"""关系化接口版本的协议无关配置表示；不存储整份版本 JSON。"""
from copy import deepcopy
from src.apps.auto_api.enums import ApiBodyTypeEnum, ApiProtocolTypeEnum, MethodEnum
from src.apps.auto_api.schemas.config_fields import default_api_info_config


MODULE_COVERAGE_DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def format_api_case(instance):
    from src.apps.auto_api.api.serializers.api_case_presentation import ApiCaseSerializersC

    return ApiCaseSerializersC(instance=instance).data if instance is not None else None


def api_info_configuration(version, *, descriptor_file_path=None):
    payload = default_api_info_config()
    for key in ('url', 'protocol_type', 'posterior_json_path', 'posterior_re', 'posterior_func'):
        payload[key] = deepcopy(getattr(version, key))
    payload['status'] = version.execution_status
    protocol = version.protocol_type
    if protocol not in (ApiProtocolTypeEnum.MCP.value, ApiProtocolTypeEnum.GRPC.value,
                        ApiProtocolTypeEnum.WEBSOCKET.value):
        config = getattr(version, 'http_config', None)
        if config is not None:
            for key in ('method', 'headers', 'params', 'is_text_params', 'body_type', 'body_config', 'sse_config'):
                payload[key] = deepcopy(getattr(config, key))
    elif protocol == ApiProtocolTypeEnum.WEBSOCKET.value:
        config = getattr(version, 'websocket_config', None)
        payload.update(method=MethodEnum.WEBSOCKET_CONNECT.value, body_type=ApiBodyTypeEnum.JSON.value)
        if config is not None:
            for key in ('headers', 'params', 'is_text_params', 'body_config'):
                payload[key] = deepcopy(getattr(config, key))
    elif protocol == ApiProtocolTypeEnum.MCP.value:
        config = getattr(version, 'mcp_protocol_config', None)
        if config is not None:
            binding = deepcopy(config.binding_snapshot)
            binding.update(mcp_config=deepcopy(config.mcp_config), input_schema=deepcopy(config.input_schema),
                output_schema=deepcopy(config.output_schema), schema_hash=config.schema_hash)
            call = binding.get('mcp_config') or {}
            payload.update(mcp_binding=binding, mcp_config=deepcopy(call),
                method=MethodEnum.MCP_CALL.value, body_type=ApiBodyTypeEnum.JSON.value,
                headers=deepcopy(call.get('headers')), body_config=deepcopy(call.get('body_config')))
    elif protocol == ApiProtocolTypeEnum.GRPC.value:
        config = getattr(version, 'grpc_protocol_config', None)
        if config is not None:
            binding = {key: deepcopy(getattr(config, key)) for key in (
                'full_method', 'request_message', 'response_message', 'proto_hash',
                'request_json_schema', 'response_json_schema', 'grpc_config', 'service_name',
                'package', 'grpc_service_name', 'method_name', 'client_streaming', 'server_streaming', 'tls_enabled')}
            binding.update(service_id=config.grpc_service_id, method_id=config.grpc_method_id,
                descriptor_file_id=config.descriptor_file_id,
                descriptor_file_path=descriptor_file_path)
            payload.update(grpc_binding=binding, method=MethodEnum.GRPC_CALL.value,
                body_type=ApiBodyTypeEnum.JSON.value,
                body_config=deepcopy((config.grpc_config or {}).get('body_config')))
    return payload
