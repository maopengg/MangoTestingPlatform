from rest_framework import serializers
from src.apps.auto_api.enums.info import ApiInfoVersionStatusEnum as VersionStatus
from src.apps.auto_api.models import ApiInfoRelease
from src.apps.auto_api.formatters import api_info_configuration


class ApiInfoVersionSerializer(serializers.ModelSerializer):
    version_label = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source='created_by.name', read_only=True, allow_null=True)
    updated_by_name = serializers.SerializerMethodField()
    published_by_name = serializers.CharField(source='published_by.name', read_only=True, allow_null=True)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    published_at = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)

    class Meta:
        model = ApiInfoRelease
        fields = ('id', 'api_info', 'version_no', 'version_label', 'status', 'parent_version',
                  'create_time', 'created_by_name', 'updated_by_name', 'published_by', 'published_by_name', 'published_at')

    @staticmethod
    def get_updated_by_name(instance):
        editor = instance.updated_by
        if editor is None and instance.status == VersionStatus.DRAFT.value:
            editor = instance.api_info.update_user
        return editor.name if editor else None

    @staticmethod
    def get_version_label(instance):
        if instance.version_no is not None:
            return f'V{instance.version_no}'
        status = instance.status
        if status == VersionStatus.FROZEN.value:
            return VersionStatus.FROZEN.label
        return status


class ApiInfoVersionDetailSerializer(ApiInfoVersionSerializer):
    configuration = serializers.SerializerMethodField()

    class Meta(ApiInfoVersionSerializer.Meta):
        fields = ApiInfoVersionSerializer.Meta.fields + ('configuration',)

    @staticmethod
    def get_configuration(instance):
        return api_info_configuration(instance)
