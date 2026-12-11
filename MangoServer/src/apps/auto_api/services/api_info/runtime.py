"""从关系化版本及协议子表组装瞬时执行对象，不持久化完整配置 JSON。"""
import hashlib
from copy import deepcopy
from pathlib import Path
from typing import Any

from django.conf import settings
from src.apps.auto_api.enums import ApiBodyTypeEnum, ApiProtocolTypeEnum, MethodEnum
from src.apps.auto_api.enums.info import ApiInfoVersionStatusEnum as VersionStatus
from src.apps.auto_api.exceptions import (AutoApiError, API_VERSION_API_INFO_NOT_FOUND,
    API_VERSION_API_INFO_VERSION_INVALID, MCP_API_API_INFO_BINDING_INVALID, GRPC_API_API_INFO_BINDING_REQUIRED)
from src.apps.auto_api.models import (ApiInfo, ApiInfoRelease, ApiInfoHttpConfig, ApiInfoWebSocketConfig,
    ApiInfoMcpConfig, ApiInfoGrpcConfig)
from src.apps.auto_api.schemas.config_fields import API_INFO_CONFIG_FIELDS, API_INFO_CONFIG_DEFAULTS, default_api_info_config
from src.apps.auto_api.schemas.version import ApiInfoConfigurationModel
from src.apps.auto_api.selectors.info_version import ApiInfoVersionSelector


class ApiInfoRuntimeService:
    @staticmethod
    def _materialize_descriptor_file(file_data) -> str | None:
        """Return a local descriptor path for both local and object storage backends."""
        if not file_data or not file_data.test_file:
            return None
        try:
            path = file_data.test_file.path
            if path:
                return path
        except (AttributeError, NotImplementedError, OSError):
            pass

        cache_root = Path(settings.BASE_DIR) / 'runtime' / 'grpc-descriptors'
        cache_root.mkdir(parents=True, exist_ok=True)
        version = str(getattr(file_data, 'update_time', '') or '')
        cache_key = hashlib.sha256(
            f'{file_data.id}:{file_data.test_file.name}:{version}'.encode('utf-8'),
        ).hexdigest()[:24]
        local_path = cache_root / f'{file_data.id}-{cache_key}.desc'
        if not local_path.exists():
            temporary_path = local_path.with_suffix('.tmp')
            try:
                with file_data.test_file.open('rb') as source, temporary_path.open('wb') as target:
                    while True:
                        chunk = source.read(1024 * 1024)
                        if not chunk:
                            break
                        target.write(chunk)
                temporary_path.replace(local_path)
            finally:
                if temporary_path.exists():
                    temporary_path.unlink()
        return str(local_path)


    @classmethod
    def version_configuration(cls, version, *, materialize_descriptors=False):
        from src.apps.auto_api.formatters import api_info_configuration
        config = getattr(version, 'grpc_protocol_config', None) if materialize_descriptors else None
        descriptor = cls._materialize_descriptor_file(config.descriptor_file) if config else None
        return api_info_configuration(version, descriptor_file_path=descriptor)

    @classmethod
    def current_payload(cls, api_info, *, materialize_descriptors=True):
        version = getattr(api_info, '_api_version', None)
        if version is None:
            cached = getattr(api_info, 'editing_versions', None)
            version = (cached[0] if cached else None) if cached is not None else ApiInfoVersionSelector.draft(api_info.id)
        return cls.version_configuration(version, materialize_descriptors=materialize_descriptors) if version else default_api_info_config()

    @classmethod
    def merge_editing_payload(
            cls,
            api_info: ApiInfo,
            patch: dict[str, Any] | None,
    ) -> dict[str, Any]:
        payload = cls.current_payload(api_info)
        # protocol_config 是由各协议编辑态表生成的快照。部分更新必须以扁平字段
        # 为准并在保存后重新生成，否则旧快照会在 normalize_payload 中覆盖新值。
        payload.pop('protocol_config', None)
        patch = deepcopy(patch or {})
        if (patch.get('protocol_type', payload.get('protocol_type')) == ApiProtocolTypeEnum.MCP.value
                and any(field in patch for field in ('headers', 'body_config', 'mcp_config', 'mcp_binding'))):
            cls.merge_mcp_editing_config(payload, patch)
        if (patch.get('protocol_type', payload.get('protocol_type')) == ApiProtocolTypeEnum.GRPC.value
                and any(field in patch for field in ('body_config', 'grpc_binding'))):
            binding = deepcopy(patch.get('grpc_binding', payload.get('grpc_binding')) or {})
            config = deepcopy(binding.get('grpc_config') or {})
            if 'body_config' in patch:
                config['body_config'] = deepcopy(patch['body_config'])
            binding['grpc_config'] = config
            patch['grpc_binding'] = binding
        payload.update(patch)
        return cls.normalize_payload(payload)

    @staticmethod
    def merge_mcp_editing_config(current: dict, patch: dict):
        # MCP 的唯一落盘位置是 Tool 绑定的 mcp_config；外层字段只是统一编辑入口。
        binding = deepcopy(patch.get('mcp_binding', current.get('mcp_binding')))
        if not isinstance(binding, dict):
            return
        config = deepcopy((current.get('mcp_binding') or {}).get('mcp_config')) or {}
        if 'mcp_binding' in patch and 'mcp_config' in binding:
            config = deepcopy(binding['mcp_config']) or {}
        if 'mcp_config' in patch:
            if patch['mcp_config'] is None:
                config = {}
            else:
                config.update(deepcopy(patch['mcp_config']))
        for field in ('headers', 'body_config'):
            if field in patch:
                config[field] = deepcopy(patch[field])
        binding['mcp_config'] = config
        patch.update(mcp_binding=binding, mcp_config=deepcopy(config),
            headers=deepcopy(config.get('headers')),
            body_config=deepcopy(config.get('body_config', {'source_type': 'value', 'body': {}})))

    @classmethod
    def normalize_payload(cls, payload: dict[str, Any] | None) -> dict[str, Any]:
        source = payload or {}
        if 'api_info' in source:
            source = ApiInfoConfigurationModel.from_payload(source).api_info
        normalized = default_api_info_config()
        for field in API_INFO_CONFIG_FIELDS:
            if field in source:
                normalized[field] = deepcopy(source[field])
        protocol_config = deepcopy(source.get('protocol_config'))
        if isinstance(protocol_config, dict):
            cls.apply_protocol_config_to_payload(normalized, protocol_config)
            normalized['protocol_config'] = protocol_config
        normalized['posterior_json_path'] = deepcopy(
            source.get('posterior_json_path', source.get('posterior_response', normalized['posterior_json_path']))
        )
        normalized['posterior_re'] = deepcopy(
            source.get('posterior_re', source.get('posterior_response_text', normalized['posterior_re']))
        )
        return normalized


    @classmethod
    def apply_payload(cls, api_info: ApiInfo, payload: dict[str, Any]) -> ApiInfo:
        source_payload = payload or {}
        payload = cls.normalize_payload(payload)
        setattr(api_info, '_protocol_config_snapshot', deepcopy(source_payload.get('protocol_config')))
        for field in API_INFO_CONFIG_FIELDS:
            if field == 'mcp_binding':
                setattr(api_info, '_mcp_binding_snapshot', deepcopy(payload.get(field)))
                continue
            if field == 'grpc_binding':
                setattr(api_info, '_grpc_binding_snapshot', deepcopy(payload.get(field)))
                continue
            setattr(api_info, field, deepcopy(payload[field]))
        return api_info


    @classmethod
    def resolve_payload(cls, api_info_id, *, allow_draft=True, release_id=None):
        if release_id is not None:
            version = ApiInfoVersionSelector.versions().filter(pk=release_id, api_info_id=api_info_id).first()
            if version is None or (not allow_draft and version.status == VersionStatus.DRAFT.value):
                raise AutoApiError(API_VERSION_API_INFO_VERSION_INVALID)
        else:
            version = (ApiInfoVersionSelector.draft(api_info_id) if allow_draft
                       else ApiInfoVersionSelector.published(api_info_id))
        if version is None:
            raise AutoApiError(API_VERSION_API_INFO_VERSION_INVALID)
        return cls.version_configuration(version, materialize_descriptors=True), version

    @classmethod
    def resolve_runtime(cls, api_info_id, *, allow_draft=True, release_id=None):
        api_info = ApiInfo.objects.filter(pk=api_info_id).first()
        if api_info is None:
            raise AutoApiError(API_VERSION_API_INFO_NOT_FOUND, value=(api_info_id,))
        payload, version = cls.resolve_payload(api_info_id, allow_draft=allow_draft, release_id=release_id)
        api_info._api_version = version
        return cls.apply_payload(api_info, payload)

    @classmethod
    def capture_runtime_payload(cls, api_info):
        return {key: deepcopy(getattr(api_info,
            '_mcp_binding_snapshot' if key == 'mcp_binding' else
            '_grpc_binding_snapshot' if key == 'grpc_binding' else key, default))
            for key, default in API_INFO_CONFIG_DEFAULTS.items()}

    @classmethod
    def capture_revision_payload(cls, api_info):
        return {'api_info': cls.capture_runtime_payload(api_info), 'runtime': {}}

    @classmethod
    def capture_mcp_binding(cls, api_info):
        if hasattr(api_info, '_mcp_binding_snapshot'):
            return deepcopy(api_info._mcp_binding_snapshot)
        return cls.current_payload(api_info, materialize_descriptors=False).get('mcp_binding')

    @classmethod
    def capture_grpc_binding(cls, api_info, *, materialize_descriptor=True):
        if hasattr(api_info, '_grpc_binding_snapshot'):
            return deepcopy(api_info._grpc_binding_snapshot)
        return cls.current_payload(api_info, materialize_descriptors=materialize_descriptor).get('grpc_binding')

    @classmethod
    def sync_protocol_config(cls, api_info, *, created_by_id=None):
        from src.apps.auto_api.services.api_info.version import ApiInfoVersionService
        version = ApiInfoVersionService.ensure_draft(api_info.id, created_by_id=created_by_id)
        if version.status != VersionStatus.DRAFT.value:
            raise AutoApiError(API_VERSION_API_INFO_VERSION_INVALID)
        payload = cls.capture_runtime_payload(api_info)
        for key in ('url', 'protocol_type', 'posterior_json_path', 'posterior_re', 'posterior_func'):
            setattr(version, key, deepcopy(payload[key]))
        version.execution_status = payload['status']
        if api_info.update_user_id is not None:
            version.updated_by_id = api_info.update_user_id
        version.save()
        models = {
            ApiProtocolTypeEnum.HTTP.value: ApiInfoHttpConfig,
            ApiProtocolTypeEnum.SSE.value: ApiInfoHttpConfig,
            ApiProtocolTypeEnum.WEBSOCKET.value: ApiInfoWebSocketConfig,
            ApiProtocolTypeEnum.MCP.value: ApiInfoMcpConfig,
            ApiProtocolTypeEnum.GRPC.value: ApiInfoGrpcConfig,
        }
        if version.protocol_type not in ApiProtocolTypeEnum.obj():
            raise AutoApiError(API_VERSION_API_INFO_VERSION_INVALID)
        selected = models.get(version.protocol_type, ApiInfoHttpConfig)
        for model in set(models.values()) - {selected}:
            model.objects.filter(release=version).delete()
        if selected is ApiInfoHttpConfig:
            fields = ('method', 'headers', 'params', 'is_text_params', 'body_type', 'body_config', 'sse_config')
            defaults = {key: deepcopy(payload[key]) for key in fields}
        elif selected is ApiInfoWebSocketConfig:
            defaults = {key: deepcopy(payload[key]) for key in ('headers', 'params', 'is_text_params', 'body_config')}
        elif selected is ApiInfoMcpConfig:
            from pydantic import ValidationError
            from src.apps.auto_api.schemas.mcp import McpBindingDefinition
            try:
                binding = McpBindingDefinition.model_validate(payload['mcp_binding']).model_dump()
            except ValidationError as error:
                raise AutoApiError(MCP_API_API_INFO_BINDING_INVALID) from error
            defaults = {key: deepcopy(binding[key]) for key in ('mcp_config', 'input_schema', 'output_schema', 'schema_hash')}
            defaults['binding_snapshot'] = {key: deepcopy(value) for key, value in binding.items() if key not in defaults}
        else:
            binding = payload['grpc_binding'] or {}
            if not binding.get('method_id') or not binding.get('service_id') or not binding.get('descriptor_file_id'):
                raise AutoApiError(GRPC_API_API_INFO_BINDING_REQUIRED)
            defaults = {key: deepcopy(binding.get(key)) for key in ('full_method', 'request_message',
                'response_message', 'proto_hash', 'request_json_schema', 'response_json_schema', 'grpc_config',
                'descriptor_file_id')}
            defaults.update(grpc_method_id=binding['method_id'], grpc_service_id=binding['service_id'])
            defaults.update({key: binding.get(key, '') for key in ('service_name', 'package', 'grpc_service_name', 'method_name')})
            defaults.update({key: bool(binding.get(key)) for key in ('client_streaming', 'server_streaming', 'tls_enabled')})
        selected.objects.update_or_create(release=version, defaults=defaults)
        api_info._api_version = ApiInfoVersionSelector.versions().get(pk=version.pk)

    @classmethod
    def apply_protocol_config_to_payload(cls, payload, protocol_config):
        payload.update(deepcopy(protocol_config.get('config') or {}))
        payload['protocol_type'] = protocol_config.get('type', payload['protocol_type'])
