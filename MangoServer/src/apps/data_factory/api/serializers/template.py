from rest_framework import serializers

from src.apps.data_factory.api.serializers.entity import DataFactoryEntitySerializerC
from src.apps.data_factory.api.serializers.mixins import ProductModuleBindingSerializerMixin
from src.apps.data_factory.models import DataFactoryTemplate, DataFactoryTemplateItem
from src.apps.test_center.formatters.related import format_product_module_compact
from src.apps.test_center.formatters.related import format_project_product
from src.apps.test_center.services.project.product_module import ProductModuleService
from src.apps.user.formatters import format_user_simple
from src.apps.test_center.selectors.querysets import TestCenterQuerySelector
from src.common.validators.serializer_fields import RelatedObjectField


# -*- coding: utf-8 -*-
# @Project: 芒果测试平台
# @Description: 数据工厂模板视图


class DataFactoryTemplateItemSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)

    def to_internal_value(self, data):
        data = dict(data or {})
        data.pop('cleanup_strategy', None)
        data.pop('enabled', None)
        return super().to_internal_value(data)

    class Meta:
        model = DataFactoryTemplateItem
        fields = '__all__'
        extra_kwargs = {
            'template': {'required': False},
        }


class DataFactoryTemplateItemSerializerC(serializers.ModelSerializer):
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    child_template_detail = serializers.SerializerMethodField()
    update_user = RelatedObjectField(formatter=format_user_simple, read_only=True)

    class Meta:
        model = DataFactoryTemplateItem
        fields = '__all__'

    @staticmethod
    def get_child_template_detail(obj):
        if not obj.child_template_id:
            return None
        template = obj.child_template
        return {
            "id": template.id,
            "name": template.name,
            "entity": {
                "id": template.entity_id,
                "name": template.entity.name if template.entity_id else None,
                "table_name": template.entity.table_name if template.entity_id else None,
            },
            "field_overrides": template.field_overrides,
            "output_config": template.output_config,
            "cleanup_strategy": template.cleanup_strategy,
            "cleanup_resources": template.cleanup_resources,
            "usage_scope": template.usage_scope,
            "status": template.status,
        }


class DataFactoryTemplateSerializer(ProductModuleBindingSerializerMixin, serializers.ModelSerializer):
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    items = DataFactoryTemplateItemSerializer(many=True, required=False)

    class Meta:
        model = DataFactoryTemplate
        fields = '__all__'
        validators = []
        read_only_fields = ('config_status',)


class DataFactoryTemplateSerializerC(serializers.ModelSerializer):
    create_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    update_time = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S', read_only=True)
    project_product = RelatedObjectField(formatter=format_project_product, cache_representation=True, read_only=True)
    module = RelatedObjectField(formatter=format_product_module_compact, read_only=True)
    entity = DataFactoryEntitySerializerC(read_only=True)
    items = DataFactoryTemplateItemSerializerC(many=True, read_only=True)
    update_user = RelatedObjectField(formatter=format_user_simple, read_only=True)

    class Meta:
        model = DataFactoryTemplate
        fields = '__all__'

    @staticmethod
    def setup_eager_loading(queryset):
        return TestCenterQuerySelector.with_project_product_display(ProductModuleService.with_full_paths(
            queryset,
            'module',
            'entity__module',
        ).select_related(
            'project_product',
            'project_product__project',
            'entity',
            'entity__project_product',
            'entity__project_product__project',
            'entity__datasource_alias',
            'entity__datasource_alias__project_product',
            'update_user',
        ).prefetch_related('items', 'items__child_template', 'items__child_template__entity'))
