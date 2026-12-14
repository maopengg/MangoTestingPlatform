from django.db.models import BooleanField, Case, CharField, F, IntegerField, OuterRef, Prefetch, Subquery, Value, When
from django.db.models.functions import Cast, Coalesce, Concat
from rest_framework import serializers
from src.apps.auto_api.enums import ApiProtocolTypeEnum, MethodEnum
from src.apps.auto_api.enums.info import ApiInfoVersionStatusEnum as VersionStatus
from src.apps.auto_api.exceptions import API_INFO_PATH_VARIABLE_INVALID, AutoApiError
from src.apps.auto_api.models import ApiCase, ApiInfo, ApiInfoRelease
from src.apps.auto_api.schemas.config_fields import API_INFO_CONFIG_FIELDS
from src.apps.auto_api.selectors.info_version import ApiInfoVersionSelector
from src.apps.auto_api.selectors.info_case_count import ApiInfoCaseCountSelector
from src.apps.auto_api.services.api_info.config import ApiInfoConfigService
from src.apps.auto_api.services.api_info.runtime import ApiInfoRuntimeService
from src.apps.test_center.formatters.related import format_product_module, format_project_product
from src.apps.test_center.formatters.related import format_project_product_summary, format_product_module_summary
from src.apps.test_center.services.project.product_module import ProductModuleService
from src.apps.user.formatters import format_user_simple
from src.apps.test_center.selectors.querysets import TestCenterQuerySelector
from src.common.validators.serializer_fields import RelatedObjectField


class ApiInfoListQuery(serializers.Serializer):
    page = serializers.IntegerField(min_value=1, required=False)
    pageSize = serializers.IntegerField(min_value=1, required=False)
    summary = serializers.ChoiceField(choices=('true', 'false'), required=False)
    url = serializers.CharField(required=False, allow_blank=True)
    publication_status = serializers.ChoiceField(choices=('published', 'unpublished'), required=False)
    publication_status__in = serializers.CharField(required=False, allow_blank=True)
    version_status = serializers.ChoiceField(choices=VersionStatus.choices(), required=False)
    version_status__in = serializers.CharField(required=False, allow_blank=True)
    bound_case_count_min = serializers.IntegerField(min_value=0, required=False)
    bound_case_count_max = serializers.IntegerField(min_value=0, required=False)

    @staticmethod
    def validate_url(value):
        if not ApiInfoConfigService.valid_path_variables(value):
            raise AutoApiError(API_INFO_PATH_VARIABLE_INVALID)
        return value

    def validate_publication_status__in(self, value):
        return self._validate_statuses(value, 'publication_status')

    def validate_version_status__in(self, value):
        return self._validate_statuses(value, 'version_status')

    def _validate_statuses(self, value, name):
        field = self.fields[name]
        return [field.run_validation(status) for status in dict.fromkeys(
            item.strip() for item in value.split(',') if item.strip()
        )]

    def validate(self, attrs):
        minimum, maximum = attrs.get('bound_case_count_min'), attrs.get('bound_case_count_max')
        if minimum is not None and maximum is not None and minimum > maximum:
            raise serializers.ValidationError({'bound_case_count_max': '最大值不能小于最小值。'})
        return attrs


class ApiInfoSerializersC(serializers.ModelSerializer):
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    project_product = RelatedObjectField(formatter=format_project_product, cache_representation=True, read_only=True)
    module = RelatedObjectField(formatter=format_product_module, read_only=True)
    update_user = RelatedObjectField(formatter=format_user_simple, read_only=True)
    url = serializers.CharField(read_only=True, allow_null=True)
    protocol_type = serializers.CharField(read_only=True, allow_null=True)
    status = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = ApiInfo
        fields = '__all__'

    @staticmethod
    def setup_eager_loading(queryset):
        queryset = TestCenterQuerySelector.with_project_product_display(queryset)
        return ProductModuleService.with_full_paths(queryset, 'module').select_related(
            'project_product', 'project_product__project', 'update_user').prefetch_related(
                Prefetch('versions', queryset=ApiInfoVersionSelector.versions().filter(
                    status=VersionStatus.DRAFT.value), to_attr='editing_versions'))

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data.update(ApiInfoRuntimeService.current_payload(instance, materialize_descriptors=False))
        return data


class ApiInfoListSerializersC(ApiInfoSerializersC):
    bound_case_count = serializers.IntegerField(read_only=True)
    draft_release_id = serializers.IntegerField(read_only=True, allow_null=True)
    published_release_id = serializers.IntegerField(read_only=True, allow_null=True)
    published_version_no = serializers.IntegerField(read_only=True, allow_null=True)
    published_version_label = serializers.CharField(read_only=True, allow_null=True)
    publication_status = serializers.CharField(read_only=True)
    has_unpublished_changes = serializers.BooleanField(read_only=True)

    @staticmethod
    def setup_publication_loading(queryset):
        published = ApiInfoRelease.objects.filter(api_info_id=OuterRef('pk'), status=VersionStatus.PUBLISHED.value)
        draft = ApiInfoRelease.objects.filter(api_info_id=OuterRef('pk'), status=VersionStatus.DRAFT.value)
        return ApiInfoCaseCountSelector.with_count(queryset).annotate(
            draft_release_id=Subquery(draft.values('id')[:1]),
            published_release_id=Subquery(published.values('id')[:1]),
            published_version_no=Subquery(published.values('version_no')[:1]),
            published_at=Subquery(published.values('published_at')[:1]),
        ).annotate(has_unpublished_changes=Case(
            When(published_release_id__isnull=True, then=Value(False)),
            When(update_time__gt=F('published_at'), then=Value(True)),
            default=Value(False), output_field=BooleanField()),
            published_version_label=Case(When(published_release_id__isnull=False,
                then=Concat(Value('V'), Cast('published_version_no', CharField()))),
                default=Value(None), output_field=CharField()),
        ).annotate(publication_status=Case(
            When(published_release_id__isnull=True, then=Value('unpublished')),
            When(has_unpublished_changes=True, then=Value('draft_changed')),
            default=Value('published'), output_field=CharField()))

    @staticmethod
    def setup_eager_loading(queryset):
        return ApiInfoSerializersC.setup_eager_loading(ApiInfoListSerializersC.setup_publication_loading(queryset))


class ApiInfoSummarySerializers(ApiInfoListSerializersC):
    method = serializers.IntegerField(read_only=True)
    project_product = RelatedObjectField(formatter=format_project_product_summary, read_only=True)
    module = RelatedObjectField(formatter=format_product_module_summary, read_only=True)

    class Meta:
        model = ApiInfo
        fields = ('id', 'name', 'url', 'protocol_type', 'method', 'status', 'project_product', 'module',
            'update_user', 'create_time', 'update_time', 'draft_release_id', 'published_release_id',
            'published_version_no', 'published_version_label', 'publication_status',
            'has_unpublished_changes', 'bound_case_count')

    def to_representation(self, instance):
        return serializers.ModelSerializer.to_representation(self, instance)

    @staticmethod
    def setup_eager_loading(queryset):
        draft = ApiInfoRelease.objects.filter(api_info_id=OuterRef('pk'), status=VersionStatus.DRAFT.value)
        return ProductModuleService.with_full_paths(ApiInfoListSerializersC.setup_publication_loading(queryset),
            'module').select_related('project_product', 'project_product__project', 'module', 'update_user').annotate(
            method=Case(
                When(protocol_type=ApiProtocolTypeEnum.MCP.value, then=Value(MethodEnum.MCP_CALL.value)),
                When(protocol_type=ApiProtocolTypeEnum.GRPC.value, then=Value(MethodEnum.GRPC_CALL.value)),
                When(protocol_type=ApiProtocolTypeEnum.WEBSOCKET.value, then=Value(MethodEnum.WEBSOCKET_CONNECT.value)),
                default=Coalesce(Subquery(draft.values('http_config__method')[:1]), Value(MethodEnum.GET.value)),
                output_field=IntegerField()))


class ApiInfoBoundCaseSerializers(serializers.ModelSerializer):
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    case_id = serializers.IntegerField(source='id', read_only=True)
    case_name = serializers.CharField(source='name', read_only=True)
    case_status = serializers.IntegerField(source='status', read_only=True)
    case_people_id = serializers.IntegerField(source='case_people.id', read_only=True)
    case_people_name = serializers.CharField(source='case_people.name', read_only=True)
    update_user_name = serializers.CharField(source='update_user.name', read_only=True)
    project_product_id = serializers.IntegerField(source='project_product.id', read_only=True)
    project_product_name = serializers.CharField(source='project_product.name', read_only=True)
    module_id = serializers.IntegerField(source='module.id', read_only=True)
    module_name = serializers.CharField(source='module.name', read_only=True)

    class Meta:
        model = ApiCase
        fields = (
            'case_id',
            'case_name',
            'case_status',
            'scenario_tags',
            'case_people_id',
            'case_people_name',
            'update_user_name',
            'project_product_id',
            'project_product_name',
            'module_id',
            'module_name',
            'create_time',
            'update_time',
        )
