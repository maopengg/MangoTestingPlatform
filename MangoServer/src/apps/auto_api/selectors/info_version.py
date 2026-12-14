"""接口版本及协议配置查询，不写入草稿。"""
from django.db.models import Exists, OuterRef, Subquery, prefetch_related_objects

from src.apps.auto_api.enums.info import ApiInfoVersionStatusEnum as VersionStatus
from src.apps.auto_api.enums.protocol import ApiProtocolTypeEnum
from src.apps.auto_api.models import ApiInfoRelease


class ApiInfoVersionSelector:
    @staticmethod
    def history_release_labels(release_ids):
        labels = VersionStatus.obj()
        return {
            (info_id, release_id): (
                f'{labels[status]} V{number}' if number else
                f'{labels[status]} #{release_id}' if status != VersionStatus.DRAFT.value else labels[status]
            )
            for info_id, release_id, status, number in ApiInfoRelease.objects.filter(pk__in=release_ids)
            .values_list('api_info_id', 'id', 'status', 'version_no')
            if status in labels
        }

    @staticmethod
    def preload_configuration(versions):
        relations = {
            ApiProtocolTypeEnum.WEBSOCKET.value: 'websocket_config',
            ApiProtocolTypeEnum.MCP.value: 'mcp_protocol_config',
            ApiProtocolTypeEnum.GRPC.value: 'grpc_protocol_config',
        }
        grouped = {}
        for version in versions:
            if version is not None:
                relation = relations.get(version.protocol_type, 'http_config')
                grouped.setdefault(relation, []).append(version)
        for relation, rows in grouped.items():
            prefetch_related_objects(rows, relation)

    @staticmethod
    def versions():
        return ApiInfoRelease.objects.select_related('api_info', 'api_info__update_user', 'created_by', 'updated_by',
            'published_by', 'http_config',
            'websocket_config', 'mcp_protocol_config', 'grpc_protocol_config',
            'grpc_protocol_config__descriptor_file')

    @classmethod
    def draft(cls, api_info_id):
        return cls.versions().filter(api_info_id=api_info_id, status=VersionStatus.DRAFT.value).first()

    @classmethod
    def published(cls, api_info_id):
        return cls.versions().filter(api_info_id=api_info_id, status=VersionStatus.PUBLISHED.value).first()

    @staticmethod
    def filter_url(queryset, url):
        if not url:
            return queryset
        return queryset.filter(url__contains=url)

    @staticmethod
    def filter_publication_status(queryset, statuses):
        if not statuses or len(statuses) > 1:
            return queryset
        published = Exists(ApiInfoRelease.objects.filter(
            api_info_id=OuterRef('pk'), status=VersionStatus.PUBLISHED.value,
        ))
        return queryset.filter(published if statuses[0] == 'published' else ~published)

    @staticmethod
    def filter_version_statuses(queryset, statuses):
        if not statuses:
            return queryset
        return queryset.filter(Exists(ApiInfoRelease.objects.filter(
            api_info_id=OuterRef('pk'), status__in=statuses,
        )))

    @staticmethod
    def with_configuration(queryset):
        draft = ApiInfoRelease.objects.filter(api_info_id=OuterRef('pk'), status=VersionStatus.DRAFT.value)
        return queryset.annotate(**{field: Subquery(draft.values(source)[:1]) for field, source in (
            ('url', 'url'), ('protocol_type', 'protocol_type'), ('status', 'execution_status'),
            ('method', 'http_config__method'), ('draft_release_id', 'id'))})
