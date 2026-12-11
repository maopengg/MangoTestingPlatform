"""接口身份加关系化版本；发布配置不可变，修改统一进入独立草稿。"""
import hashlib
import json
from copy import deepcopy
from dataclasses import asdict, dataclass

from django.db import models, transaction
from django.utils import timezone

from src.apps.auto_api.enums import ApiProtocolTypeEnum
from src.apps.auto_api.enums.info import ApiInfoVersionStatusEnum as VersionStatus
from src.apps.auto_api.exceptions import (AutoApiError, API_VERSION_API_INFO_NOT_FOUND,
    API_VERSION_API_INFO_VERSION_INVALID, API_VERSION_API_INFO_REVISION_NOT_FOUND,
    AUTO_API_API_INFO_VERSION_STEP_REVISION_DELETE_NOT_ALLOWED,
    AUTO_API_API_INFO_VERSION_REVISION_VERSION_DELETE_NOT_ALLOWED,
    AUTO_API_API_INFO_VERSION_REVISION_DELETE_NOT_ALLOWED,
    GRPC_API_API_INFO_BINDING_REQUIRED, MCP_API_API_INFO_VERSION_RECORD_EXECUTION_BINDING_REQUIRED)
from src.apps.auto_api.models import (ApiInfo, ApiInfoRelease, ApiCaseDetailed,
    ApiInfoHttpConfig, ApiInfoWebSocketConfig, ApiInfoMcpConfig, ApiInfoGrpcConfig)
from src.apps.auto_api.selectors.info_version import ApiInfoVersionSelector
from src.apps.auto_api.exceptions.definitions import API_INFO_VERSION_EXECUTION_EVIDENCE_EXISTS
from src.apps.test_center.selectors.execution_result import ExecutionResultAccessSelector


@dataclass(frozen=True)
class ApiInfoPublicationState:
    publication_status: str
    draft_release_id: int | None
    published_release_id: int | None
    published_version_no: int | None
    published_version_label: str | None
    has_unpublished_changes: bool

    def to_dict(self):
        return asdict(self)


class ApiInfoVersionService:
    @staticmethod
    def checksum(payload):
        canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
        return hashlib.sha256(canonical.encode('utf-8')).hexdigest()

    @staticmethod
    def lock_info(api_info_id):
        info = ApiInfo.objects.select_for_update().filter(pk=api_info_id).first()
        if info is None:
            raise AutoApiError(API_VERSION_API_INFO_NOT_FOUND, value=(api_info_id,))
        return info

    @staticmethod
    def touch(info, operator_id):
        info.update_user_id = operator_id
        info.save(update_fields=['update_time', 'update_user'])

    @classmethod
    @transaction.atomic
    def ensure_draft(cls, api_info_id, *, created_by_id=None):
        cls.lock_info(api_info_id)
        draft = ApiInfoVersionSelector.draft(api_info_id)
        if draft is not None:
            return draft
        current = ApiInfoVersionSelector.published(api_info_id)
        return cls.copy_configuration(current, status=VersionStatus.DRAFT.value, created_by_id=created_by_id) if current else (
            ApiInfoRelease.objects.create(api_info_id=api_info_id, url='', created_by_id=created_by_id))

    @classmethod
    def copy_configuration(cls, source, *, status, created_by_id=None, updated_by_id=None):
        fields = {field.attname: deepcopy(getattr(source, field.attname))
            for field in source._meta.concrete_fields if field.name not in {
                'id', 'version_no', 'status', 'parent_version', 'create_time',
                'created_by', 'updated_by', 'published_by', 'published_at'}}
        target = ApiInfoRelease.objects.create(**fields, status=status, parent_version=source,
            created_by_id=created_by_id, updated_by_id=updated_by_id)
        for model in (ApiInfoHttpConfig, ApiInfoWebSocketConfig, ApiInfoMcpConfig, ApiInfoGrpcConfig):
            config = model.objects.filter(release=source).first()
            if config is not None:
                values = {field.attname: deepcopy(getattr(config, field.attname))
                    for field in config._meta.concrete_fields if field.name not in {'id', 'release'}}
                model.objects.create(release=target, **values)
        return target

    @classmethod
    @transaction.atomic
    def record_current(cls, api_info_id, *, operator_id=None, source='system', summary=None):
        info = cls.lock_info(api_info_id)
        draft = cls.ensure_draft(api_info_id)
        cls.verify_version(draft, executable=True)
        return cls.copy_configuration(draft, status=VersionStatus.FROZEN.value, created_by_id=operator_id,
                                      updated_by_id=draft.updated_by_id or info.update_user_id)

    @classmethod
    def verify_version(cls, version, *, executable=False):
        from src.apps.auto_api.services.api_info.runtime import ApiInfoRuntimeService
        if version.api_info_id is None:
            raise AutoApiError(API_VERSION_API_INFO_VERSION_INVALID)
        config = ApiInfoRuntimeService.version_configuration(version)
        if executable and not config['url']:
            raise AutoApiError(API_VERSION_API_INFO_VERSION_INVALID)
        if executable and version.protocol_type == ApiProtocolTypeEnum.MCP.value:
            binding = config['mcp_binding'] or {}
            if not binding.get('tool_name') or not binding.get('tool_type'):
                raise AutoApiError(MCP_API_API_INFO_VERSION_RECORD_EXECUTION_BINDING_REQUIRED)
        if executable and version.protocol_type == ApiProtocolTypeEnum.GRPC.value:
            binding = config['grpc_binding'] or {}
            if not all(binding.get(key) for key in ('full_method', 'request_message', 'response_message', 'descriptor_file_id')):
                raise AutoApiError(GRPC_API_API_INFO_BINDING_REQUIRED)
        if executable and version.protocol_type not in (ApiProtocolTypeEnum.MCP.value,
                ApiProtocolTypeEnum.GRPC.value, ApiProtocolTypeEnum.WEBSOCKET.value):
            if not ApiInfoHttpConfig.objects.filter(release=version).exists():
                raise AutoApiError(API_VERSION_API_INFO_VERSION_INVALID)
        if executable and version.protocol_type == ApiProtocolTypeEnum.WEBSOCKET.value:
            if not ApiInfoWebSocketConfig.objects.filter(release=version).exists():
                raise AutoApiError(API_VERSION_API_INFO_VERSION_INVALID)

    @classmethod
    @transaction.atomic
    def publish(cls, api_info_id, release_id, *, publisher_id=None, release_note=None):
        info = cls.lock_info(api_info_id)
        version = ApiInfoVersionSelector.versions().filter(pk=release_id, api_info_id=api_info_id).first()
        if version is None:
            raise AutoApiError(API_VERSION_API_INFO_VERSION_INVALID)
        if version.status == VersionStatus.PUBLISHED.value:
            return version
        cls.verify_version(version, executable=True)
        # 草稿继续保留以便编辑；正式执行永远固定到独立配置行。
        if version.status == VersionStatus.DRAFT.value or version.version_no is not None:
            editor_id = version.updated_by_id
            if editor_id is None and version.status == VersionStatus.DRAFT.value:
                editor_id = info.update_user_id
            version = cls.copy_configuration(version, status=VersionStatus.FROZEN.value,
                                             created_by_id=publisher_id, updated_by_id=editor_id)
        versions = ApiInfoRelease.objects.filter(api_info_id=api_info_id)
        number = (versions.aggregate(maximum=models.Max('version_no'))['maximum'] or 0) + 1
        versions.filter(status=VersionStatus.PUBLISHED.value).update(status=VersionStatus.DEPRECATED.value)
        version.status, version.version_no = VersionStatus.PUBLISHED.value, number
        version.published_by_id, version.published_at = publisher_id, timezone.now()
        version.save(update_fields=['status', 'version_no', 'published_by', 'published_at'])
        draft = cls.ensure_draft(api_info_id)
        ApiInfoRelease.objects.filter(pk=draft.pk).update(parent_version_id=version.pk)
        return version

    @classmethod
    @transaction.atomic
    def checkout_to_editing(cls, api_info_id, release_id, *, operator_id=None, summary=None):
        info = cls.lock_info(api_info_id)
        target = ApiInfoVersionSelector.versions().filter(pk=release_id, api_info_id=api_info_id).first()
        if target is None or target.status == VersionStatus.DRAFT.value:
            raise AutoApiError(API_VERSION_API_INFO_VERSION_INVALID)
        draft = ApiInfoVersionSelector.draft(api_info_id)
        if draft:
            if ApiCaseDetailed.objects.filter(api_info_release=draft).exists():
                raise AutoApiError(AUTO_API_API_INFO_VERSION_STEP_REVISION_DELETE_NOT_ALLOWED)
            draft.delete()
        cls.copy_configuration(target, status=VersionStatus.DRAFT.value, created_by_id=operator_id,
                               updated_by_id=operator_id)
        cls.touch(info, operator_id)
        return info

    @classmethod
    def get_publication_state(cls, api_info_id):
        draft = ApiInfoVersionSelector.draft(api_info_id)
        published = ApiInfoVersionSelector.published(api_info_id)
        info = ApiInfo.objects.get(pk=api_info_id)
        changed = bool(published and draft and info.update_time > published.published_at)
        return ApiInfoPublicationState(
            publication_status='unpublished' if not published else 'draft_changed' if changed else 'published',
            draft_release_id=draft.pk if draft else None,
            published_release_id=published.pk if published else None,
            published_version_no=published.version_no if published else None,
            published_version_label=f'V{published.version_no}' if published else None,
            has_unpublished_changes=changed)

    @classmethod
    def resolve_current_published(cls, api_info_id):
        version = ApiInfoVersionSelector.published(api_info_id)
        if version is None:
            raise AutoApiError(API_VERSION_API_INFO_VERSION_INVALID)
        cls.verify_version(version, executable=True)
        return version

    @classmethod
    @transaction.atomic
    def delete_version(cls, api_info_id, release_id):
        cls.lock_info(api_info_id)
        version = ApiInfoRelease.objects.select_for_update().filter(pk=release_id, api_info_id=api_info_id).first()
        if version is None:
            raise AutoApiError(API_VERSION_API_INFO_REVISION_NOT_FOUND)
        if version.status not in (VersionStatus.FROZEN.value, VersionStatus.DEPRECATED.value):
            raise AutoApiError(AUTO_API_API_INFO_VERSION_REVISION_VERSION_DELETE_NOT_ALLOWED)
        if ApiCaseDetailed.objects.filter(api_info_release=version).exists():
            raise AutoApiError(AUTO_API_API_INFO_VERSION_STEP_REVISION_DELETE_NOT_ALLOWED)
        if ExecutionResultAccessSelector.has_api_info_version_evidence(api_info_id, release_id):
            raise AutoApiError(API_INFO_VERSION_EXECUTION_EVIDENCE_EXISTS)
        if version.version_no is not None and version.derived_versions.exists():
            raise AutoApiError(AUTO_API_API_INFO_VERSION_REVISION_DELETE_NOT_ALLOWED)
        version.delete()
        return {'release_id': release_id}
