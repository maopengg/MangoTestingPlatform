"""ApiInfo conversion using historical models, never live application services."""
from copy import deepcopy
from functools import cached_property
from django.db import transaction
from .payload import checksum
from .dependencies import DependencyScope
from .scope import CURRENT_SCOPE, retained_versions, selected_revisions, verify_unique_states, legacy_reference, verify_checkpoint

PROTOCOLS = {'http', 'sse', 'websocket', 'mcp', 'grpc', 'graphql', 'json_rpc', 'xml_rpc', 'soap', 'dubbo', 'thrift'}
CONFIG_FIELDS = ('url', 'protocol_type', 'posterior_json_path', 'posterior_re', 'posterior_func')
HTTP_FIELDS = ('method', 'headers', 'params', 'is_text_params', 'body_type', 'body_config', 'sse_config')

def flatten(payload):
    source = deepcopy(payload.get('api_info', payload))
    protocol = source.pop('protocol_config', None) or {}
    if protocol:
        source['protocol_type'] = protocol.get('type', source.get('protocol_type', 'http'))
        source.update(deepcopy(protocol.get('config') or {}))
    return source

class InfoConversion:
    def __init__(self, apps, connection, backup):
        self.apps, self.connection, self.alias, self.backup = apps, connection, connection.alias, backup
        self.infos, self.revisions, self.versions = (self.rows(name) for name in
            ('ApiInfo', 'ApiInfoRevision', 'ApiInfoRelease'))

    def rows(self, name, app='auto_api'):
        return self.apps.get_model(app, name).objects.using(self.alias)

    @cached_property
    def scope(self):
        return DependencyScope(self.apps, self.alias)

    def required_revisions(self):
        return self.revisions.filter(pk__in=self.scope.info_revision_ids).order_by('pk')

    def revision_config(self, revision):
        if revision.snapshot_schema_version != 2 or checksum(revision.payload) != revision.checksum:
            raise RuntimeError(f'接口修订校验失败：revision={revision.pk}')
        config = flatten(revision.payload)
        if config.get('id', revision.api_info_id) != revision.api_info_id:
            raise RuntimeError(f'接口修订归属冲突：revision={revision.pk}')
        return config

    def draft_config(self, info):
        config = {field: deepcopy(getattr(info, field)) for field in CONFIG_FIELDS}
        config['status'] = info.status
        protocol = info.protocol_type
        name = {'websocket': 'ApiInfoWebSocketConfig', 'mcp': 'ApiInfoMcpConfig',
                'grpc': 'ApiInfoGrpcConfig'}.get(protocol, 'ApiInfoHttpConfig')
        row = self.draft_protocol(name, info.pk)
        if row is None:
            raise RuntimeError(f'接口编辑配置缺失：api_info={info.pk}, protocol={protocol}')
        if protocol == 'mcp':
            binding = deepcopy(row.binding_snapshot)
            binding.update(mcp_config=deepcopy(row.mcp_config), input_schema=deepcopy(row.input_schema),
                output_schema=deepcopy(row.output_schema), schema_hash=row.schema_hash)
            config['mcp_binding'] = binding
        elif protocol == 'grpc':
            binding = {key: deepcopy(getattr(row, key)) for key in ('full_method', 'request_message',
                'response_message', 'proto_hash', 'request_json_schema', 'response_json_schema', 'grpc_config')}
            service, method = row.grpc_service, row.grpc_method
            binding.update(service_id=service.pk, method_id=method.pk, descriptor_file_id=service.descriptor_file_id,
                service_name=service.name, package=service.package or '', grpc_service_name=service.service_name,
                method_name=method.name, client_streaming=method.client_streaming,
                server_streaming=method.server_streaming, tls_enabled=service.tls_enabled)
            config['grpc_binding'] = binding
        else:
            config.update({key: deepcopy(getattr(row, key)) for key in HTTP_FIELDS if hasattr(row, key)})
            config['url'] = row.url
        return config

    def draft_protocol(self, name, info_id):
        return self.rows(name).filter(api_info_id=info_id).first()

    def preflight(self):
        verify_unique_states(self.versions, 'api_info_id')
        for marker in self.versions.exclude(migration_mapping={}).values_list('migration_mapping', flat=True):
            verify_checkpoint(marker, self.backup)
        owners = dict(self.required_revisions().values_list('pk', 'api_info_id'))
        if set(owners) != self.scope.info_revision_ids:
            raise RuntimeError('现有 Case/任务依赖的接口修订缺失；不能替换为当前版')
        info_ids = set(self.infos.values_list('pk', flat=True))
        if any(owner not in info_ids for owner in owners.values()):
            raise RuntimeError('存在没有接口身份的旧接口修订')
        for name in ('ApiInfoHttpConfig', 'ApiInfoWebSocketConfig', 'ApiInfoMcpConfig', 'ApiInfoGrpcConfig'):
            orphan = self.rows(name).filter(release__isnull=True).exclude(api_info_id__in=info_ids)
            if orphan.exists():
                raise RuntimeError(f'存在孤立协议配置：{name}, ids={list(orphan.values_list("pk", flat=True)[:20])}')
        for revision in self.required_revisions().iterator(chunk_size=100):
            self.validate_config(self.revision_config(revision), revision.api_info_id)
        for version in self.scope.info_versions(self.versions).filter(migration_mapping={}).iterator(chunk_size=100):
            if owners.get(version.revision_id) != version.api_info_id:
                raise RuntimeError(f'接口发布关联缺失：release={version.pk}')
        for info in self.infos.iterator(chunk_size=100):
            self.validate_config(self.draft_config(info), info.pk)
        self.validate_evaluation_references()

    def validate_evaluation_references(self):
        for name, field in [('EvaluationCase', 'config'), ('EvaluationDatasetItem', 'data_source'),
                            ('EvaluationDatasetVersion', 'schema_snapshot')]:
            for row in self.rows(name, 'evaluation').iterator(chunk_size=100):
                config = deepcopy(getattr(row, field) or {})
                target = config.get('target', config)
                binding = target.get('binding')
                if isinstance(binding, dict):
                    ref = binding.get('version_ref') or {}
                    if ref.get('kind') in ('api_info_revision', 'api_info_release') and binding.get('ref_id'):
                        self.validate_reference(binding['ref_id'], ref['id'], ref['kind'] == 'api_info_revision')
                    if binding.get('revision_id') or binding.get('release_id'):
                        self.validate_reference(binding.get('ref_id') or binding.get('api_info_id'),
                            binding.get('revision_id') or binding['release_id'], bool(binding.get('revision_id')))
                for binding in (config.get('workflow') or {}).get('bindings', []):
                    if binding.get('revision_id') or binding.get('release_id'):
                        self.validate_reference(binding.get('ref_id') or binding.get('api_info_id'),
                            binding.get('revision_id') or binding['release_id'], bool(binding.get('revision_id')))

    def validate_reference(self, info_id, value, revision):
        rows = self.revisions if revision else self.versions
        if not rows.filter(pk=value,api_info_id=info_id).exists():
            raise RuntimeError('评测固定的接口配置缺失或跨接口归属')

    def validate_config(self, config, info_id):
        protocol = config.get('protocol_type', 'http')
        if protocol not in PROTOCOLS:
            raise RuntimeError(f'不支持的接口协议：api_info={info_id}, protocol={protocol}')
        if protocol == 'mcp' and not (config.get('mcp_binding') or {}).get('tool_name'):
            raise RuntimeError(f'MCP工具绑定缺失：api_info={info_id}')
        if protocol == 'grpc':
            binding = config.get('grpc_binding') or {}
            if not all(binding.get(key) for key in ('service_id', 'method_id', 'full_method',
                    'request_message', 'response_message', 'descriptor_file_id')):
                raise RuntimeError(f'gRPC固定协议证据不完整：api_info={info_id}')
        for key in ('posterior_json_path', 'posterior_re'):
            if not isinstance(config.get(key, []), list):
                raise RuntimeError(f'接口配置结构异常：api_info={info_id}, field={key}')

    def config_values(self, config):
        protocol = config.get('protocol_type', 'http')
        if protocol == 'mcp':
            binding = deepcopy(config['mcp_binding'])
            values = {key: binding.pop(key, None) for key in ('mcp_config', 'input_schema', 'output_schema', 'schema_hash')}
            values['binding_snapshot'] = binding
            return 'ApiInfoMcpConfig', values
        if protocol == 'grpc':
            binding = config['grpc_binding']
            values = {key: deepcopy(binding.get(key)) for key in ('full_method', 'request_message',
                'response_message', 'proto_hash', 'request_json_schema', 'response_json_schema', 'grpc_config',
                'descriptor_file_id')}
            values.update(grpc_service_id=binding['service_id'], grpc_method_id=binding['method_id'])
            values.update({key: binding.get(key) or '' for key in ('service_name', 'package', 'grpc_service_name', 'method_name')})
            values.update({key: bool(binding.get(key)) for key in ('client_streaming', 'server_streaming', 'tls_enabled')})
            return 'ApiInfoGrpcConfig', values
        fields = ('headers', 'params', 'is_text_params', 'body_config') if protocol == 'websocket' else HTTP_FIELDS
        defaults = {'method': 0, 'is_text_params': 1, 'body_type': 'none'}
        return ('ApiInfoWebSocketConfig' if protocol == 'websocket' else 'ApiInfoHttpConfig',
            {key: deepcopy(config.get(key, defaults.get(key))) for key in fields})

    def write_config(self, version, config, source):
        self.validate_config(config, version.api_info_id)
        fields = {key: deepcopy(config.get(key, [] if key in ('posterior_json_path', 'posterior_re') else None))
                  for key in CONFIG_FIELDS}
        fields.update(url=config.get('url') or '', protocol_type=config.get('protocol_type', 'http'),
                      execution_status=config.get('status', 2))
        self.versions.filter(pk=version.pk).update(**fields)
        name, values = self.config_values(config)
        rows = self.rows(name)
        if 'url' in {field.name for field in rows.model._meta.fields}:
            values['url'] = config.get('url') or ''
        rows.update_or_create(release_id=version.pk, defaults=values)
        self.versions.filter(pk=version.pk).update(migration_mapping={
            'backup': self.backup, 'scope': CURRENT_SCOPE, 'source': source, 'configuration': checksum(config),
            'required_dependency': version.status == 'archived'})

    def create_version(self, info_id, status):
        return self.versions.create(api_info_id=info_id, status=status, is_current=False,
            version_no=None, version_label='', revision_id=None, url='')

    def convert(self):
        for version in self.scope.info_versions(self.versions).filter(migration_mapping={}).iterator(chunk_size=100):
            with transaction.atomic(using=self.alias):
                revision = self.revisions.get(pk=version.revision_id)
                if version.pk not in self.scope.current_info_ids:
                    self.versions.filter(pk=version.pk).update(status='archived', is_current=False)
                    version.status = 'archived'
                self.write_config(version, self.revision_config(revision), f'revision:{revision.pk}')
                if version.status == 'prepublished':
                    self.versions.filter(pk=version.pk).update(version_no=None)
        for revision in self.required_revisions().iterator(chunk_size=100):
            version = self.scope.info_versions(self.versions).filter(revision_id=revision.pk).first()
            if version is None:
                with transaction.atomic(using=self.alias):
                    version = self.create_version(revision.api_info_id, 'archived')
                    version.revision_id = revision.pk
                    self.versions.filter(pk=version.pk).update(revision_id=revision.pk, create_time=revision.create_time)
                    self.scope.info_release_ids.add(version.pk)
                    self.write_config(version, self.revision_config(revision), f'revision:{revision.pk}')
            self.revisions.filter(pk=revision.pk).update(migration_release_id=version.pk)
        for info in self.infos.filter(migration_draft__isnull=True).order_by('id').iterator(chunk_size=100):
            with transaction.atomic(using=self.alias):
                config = self.draft_config(info)
                draft = self.create_version(info.pk, 'draft')
                self.write_config(draft, config, f'draft:{info.pk}')
                self.infos.filter(pk=info.pk).update(migration_draft_id=draft.pk)
        for info in self.infos.filter(pk__in=self.scope.editing_info_ids, migration_frozen__isnull=True):
            with transaction.atomic(using=self.alias):
                frozen = self.create_version(info.pk, 'archived')
                self.write_config(frozen, self.draft_config(info), f'editing-pin:{info.pk}')
                self.infos.filter(pk=info.pk).update(migration_frozen_id=frozen.pk)
                self.scope.info_release_ids.add(frozen.pk)

    def binding(self, info_id, revision_id=None, release_id=None):
        if release_id is not None:
            version = self.versions.get(pk=release_id, api_info_id=info_id)
            if revision_id and version.revision_id != revision_id:
                raise RuntimeError('接口旧修订和发布引用不一致')
            return version.pk if version.pk in self.scope.info_release_ids else None
        if revision_id is not None:
            self.revisions.get(pk=revision_id, api_info_id=info_id)
            version = self.scope.info_versions(self.versions).filter(api_info_id=info_id, revision_id=revision_id).first()
            return version.pk if version else None
        return None

    def step_binding(self, info_id, revision_id=None):
        if revision_id:
            revision = self.revisions.get(pk=revision_id, api_info_id=info_id)
            self.revision_config(revision)
            return revision.migration_release_id
        info = self.infos.get(pk=info_id)
        self.draft_config(info)
        return info.migration_frozen_id

    def configuration_identity(self, config):
        name, values = self.config_values(config)
        return (name, values, {key: config.get(key, [] if key in ('posterior_json_path', 'posterior_re') else None)
                              for key in CONFIG_FIELDS}, config.get('status', 2))

    def convert_references(self):
        from .evidence import preserve_history_enabled
        results = self.rows('ExecutionResult', 'test_center').filter(target_type='api_info')
        if preserve_history_enabled():
            results = results.none()
        for row in results.iterator(chunk_size=100):
            if row.revision_id or row.release_id:
                version_id = self.binding(row.target_id, row.revision_id, row.release_id)
                snapshot = deepcopy(row.source_snapshot or {})
                if version_id is None:
                    snapshot['legacy_api_version'] = legacy_reference(row.revision_id, row.release_id)
                results.filter(pk=row.pk).update(release_id=version_id, revision_id=None, source_snapshot=snapshot)
        for name, field in [('EvaluationCase', 'config'), ('EvaluationDatasetItem', 'data_source'),
                            ('EvaluationDatasetVersion', 'schema_snapshot')]:
            rows = self.rows(name, 'evaluation')
            for row in rows.iterator(chunk_size=100):
                config = deepcopy(getattr(row, field) or {})
                target = config.get('target', config)
                binding = target.get('binding')
                if isinstance(binding, dict):
                    ref = binding.get('version_ref') or {}
                    if ref.get('kind') == 'api_info_release' and self.binding(binding['ref_id'], release_id=ref['id']) is None:
                        raise RuntimeError(f'评测依赖未保留的接口发布版：{name}={row.pk}')
                    if ref.get('kind') == 'api_info_revision' and binding.get('ref_id'):
                        version_id = self.binding(binding['ref_id'], ref['id'])
                        if version_id is None:
                            raise RuntimeError(f'评测依赖未保留的接口版本：{name}={row.pk}')
                        binding['version_ref'] = {'kind': 'api_info_release', 'id': version_id}
                        rows.filter(pk=row.pk).update(**{field: config})
                    self.workflow_binding(binding)
                for binding in (config.get('workflow') or {}).get('bindings', []):
                    self.workflow_binding(binding)
                if config != getattr(row, field):
                    rows.filter(pk=row.pk).update(**{field: config})

    def workflow_binding(self, binding):
        if binding.get('release_id') and self.binding(binding.get('ref_id') or binding.get('api_info_id'),
                release_id=binding['release_id']) is None:
            raise RuntimeError('评测工作流依赖未保留的接口发布版本，请先确认绑定')
        if 'revision_id' not in binding:
            return
        revision_id = binding.pop('revision_id')
        if revision_id is None:
            binding.setdefault('release_id', None)
            return
        info_id = binding.get('ref_id') or binding.get('api_info_id')
        version = self.scope.info_versions(self.versions).filter(api_info_id=info_id, revision_id=revision_id).first()
        if version is None:
            raise RuntimeError(f'评测引用的接口修订没有发布身份：api_info={info_id}, revision={revision_id}')
        binding['release_id'] = version.pk

    def verify(self):
        if self.infos.filter(migration_draft__isnull=True).exists() or self.required_revisions().filter(migration_release__isnull=True).exists():
            raise RuntimeError('仍有未迁移接口身份/修订')
        for info in self.infos.iterator(chunk_size=100):
            if self.versions.filter(api_info_id=info.pk, status='draft').count() != 1:
                raise RuntimeError(f'接口版本状态不唯一：api_info={info.pk}')
        verify_unique_states(self.versions, 'api_info_id')
        for version in (self.versions.filter(status='draft') | self.scope.info_versions(self.versions)).order_by('pk').iterator(chunk_size=100):
            marker = version.migration_mapping
            verify_checkpoint(marker, self.backup)
            if marker.get('backup') != self.backup:
                raise RuntimeError(f'接口版本未验证：release={version.pk}')
            source = self.revision_config(self.revisions.get(pk=version.revision_id)) if version.revision_id else (
                self.draft_config(self.infos.get(pk=version.api_info_id)))
            if checksum(source) != marker['configuration']:
                raise RuntimeError(f'接口源配置变化：release={version.pk}')
            if version.execution_status != source.get('status', 2):
                raise RuntimeError(f'接口执行状态转换不一致：release={version.pk}')
            for field in CONFIG_FIELDS:
                expected_value = source.get(field, [] if field in ('posterior_json_path', 'posterior_re') else None)
                if field == 'protocol_type':
                    expected_value = expected_value or 'http'
                if field == 'url':
                    expected_value = expected_value or ''
                if getattr(version, field) != expected_value:
                    raise RuntimeError(f'接口版本配置转换不一致：release={version.pk}, field={field}')
            name, expected = self.config_values(source)
            actual = self.rows(name).get(release_id=version.pk)
            if any(getattr(actual, key) != value for key, value in expected.items()):
                raise RuntimeError(f'接口协议配置转换不一致：release={version.pk}')

    def cleanup_old_protocols(self):
        for name in ('ApiInfoHttpConfig', 'ApiInfoWebSocketConfig', 'ApiInfoMcpConfig', 'ApiInfoGrpcConfig'):
            self.rows(name).filter(release__isnull=True).delete()

    def discard_history(self):
        self.versions.exclude(pk__in=self.scope.info_release_ids).exclude(status='draft').delete()
