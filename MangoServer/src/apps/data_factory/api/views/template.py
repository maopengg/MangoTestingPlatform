from django.db import transaction
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.viewsets import ViewSet

from src.apps.data_factory.api.serializers.template import DataFactoryTemplateSerializer, DataFactoryTemplateSerializerC
from src.apps.data_factory.exceptions import (
    DATA_FACTORY_TEMPLATE_STATUS_REQUIRED,
    DataFactoryError,
)
from src.apps.data_factory.models import DataFactoryTemplate
from src.apps.data_factory.services.cleanup.cleanup import DataFactoryCleanup
from src.apps.data_factory.services.preview.configuration_preview import DataFactoryConfigurationPreviewService
from src.apps.data_factory.services.preview.preview import DataFactoryPreviewService
from src.apps.data_factory.services.execution.runner import DataFactoryRunner
from src.apps.data_factory.services.assets.template import DataFactoryTemplateService
from src.apps.data_factory.services.assets.template_deletion import DataFactoryTemplateDeletionService
from src.apps.data_factory.services.assets.template_mutation import DataFactoryTemplateMutationService
from src.common.decorators.error_response import error_response
from src.common.responses.model_crud import ModelCRUD
from src.common.responses.response_data import ResponseData
from src.common.responses.response_msg import RESPONSE_MSG_0001, RESPONSE_MSG_0002, RESPONSE_MSG_0003, \
    RESPONSE_MSG_0004, \
    RESPONSE_MSG_0082, RESPONSE_MSG_0005, RESPONSE_MSG_0210


# -*- coding: utf-8 -*-
# @Project: 芒果测试平台
# @Description: 数据工厂模板视图


class DataFactoryTemplateCRUD(ModelCRUD):
    model = DataFactoryTemplate
    queryset = DataFactoryTemplate.objects.all()
    serializer_class = DataFactoryTemplateSerializerC
    serializer = DataFactoryTemplateSerializer
    page_permission_key = 'data_factory.template'
    not_matching_str = ModelCRUD.not_matching_str + ['entity', 'usage_scope']

    @error_response('system')
    @transaction.atomic
    def delete(self, request: Request):
        """删除数据工厂场景模板"""
        template_id = request.query_params.get('id')
        ids = [int(template_id)] if template_id else [
            int(value) for value in request.query_params.getlist('id[]')
        ]
        templates = list(self.model.objects.filter(pk__in=ids).select_for_update().order_by('pk'))
        snapshots = []
        for template in templates:
            if not self.has_instance_data_scope_permission(request, template):
                return ResponseData.fail(RESPONSE_MSG_0210)
            snapshots.append((template, self.capture_config_snapshot(template).snapshot))
        DataFactoryTemplateDeletionService.delete_many(ids)
        for template, snapshot in snapshots:
            self.record_config_delete(template, snapshot, request=request)
        return ResponseData.success(RESPONSE_MSG_0005)

    @error_response('system')
    def post(self, request: Request):
        """新增数据工厂场景模板"""
        serializer = self.serializer(data=self.with_update_user(request, request.data.copy()))
        if not serializer.is_valid():
            return ResponseData.fail(RESPONSE_MSG_0003, serializer.errors)
        instance = DataFactoryTemplateMutationService.create(
            serializer.validated_data, operator_id=self.get_request_user_id(request),
        )
        return ResponseData.success(RESPONSE_MSG_0002, self.serializer(instance).data)

    @error_response('system')
    def put(self, request: Request):
        """修改数据工厂场景模板"""
        current = self.model.objects.get(pk=request.data.get('id'))
        serializer = self.serializer(
            instance=current, data=self.with_update_user(request, request.data.copy()), partial=True,
        )
        if not serializer.is_valid():
            return ResponseData.fail(RESPONSE_MSG_0004, serializer.errors)
        instance = DataFactoryTemplateMutationService.update(
            current.pk, serializer.validated_data, operator_id=self.get_request_user_id(request),
        )
        return ResponseData.success(RESPONSE_MSG_0082, self.serializer(instance).data)


class DataFactoryTemplateViews(ViewSet):

    @action(methods=['post'], detail=False)
    @error_response('system')
    def copy(self, request: Request):
        """复制数据工厂场景模板"""
        template = DataFactoryTemplateMutationService.copy(
            request.data.get('id'), name=request.data.get('name'),
            operator_id=ModelCRUD.get_request_user_id(request), test_env=request.data.get('test_env'),
        )
        return ResponseData.success(RESPONSE_MSG_0001, DataFactoryTemplateSerializer(template).data)

    @action(methods=['put'], detail=False)
    @error_response('system')
    def status(self, request: Request):
        """设置数据工厂场景模板启用状态"""
        if request.data.get('status') is None:
            raise DataFactoryError(DATA_FACTORY_TEMPLATE_STATUS_REQUIRED)
        template = DataFactoryTemplateService.set_status(
            request.data.get('id'),
            request.data.get('status'),
            update_user_id=request.user.get("id") if isinstance(request.user, dict) else None,
            test_env=request.data.get('test_env'),
        )
        return ResponseData.success(RESPONSE_MSG_0001, DataFactoryTemplateSerializer(template).data)

    @action(methods=['post'], detail=False)
    @error_response('system')
    def sync_fields(self, request: Request):
        """同步场景模板字段配置"""
        template = DataFactoryTemplateMutationService.sync_fields(
            request.data.get('id'), operator_id=ModelCRUD.get_request_user_id(request),
        )
        return ResponseData.success(RESPONSE_MSG_0001, DataFactoryTemplateSerializer(template).data)

    @action(methods=['post'], detail=False)
    @error_response('system')
    def preview(self, request: Request):
        """预览数据工厂场景模板"""
        if request.data.get('preview_mode') == 'configuration':
            result = DataFactoryConfigurationPreviewService.preview(
                request.data.get('template_id'), request.data.get('overrides'), request.data.get('context'),
                output_config=request.data.get('output_config'),
                post_insert_updates=request.data.get('post_insert_updates'), items=request.data.get('items'),
            )
            return ResponseData.success(RESPONSE_MSG_0001, result)
        result = DataFactoryPreviewService.preview_template(
            template_id=request.data.get('template_id'),
            overrides=request.data.get('overrides') or {},
            output_config=request.data.get('output_config'),
            post_insert_updates=request.data.get('post_insert_updates'),
            context=request.data.get('context') or {},
            test_object_id=request.data.get('test_object_id'),
            test_env=request.data.get('test_env'),
        )
        return ResponseData.success(RESPONSE_MSG_0001, result)

    @action(methods=['post'], detail=False)
    @error_response('system')
    def debug_run(self, request: Request):
        """调试执行数据工厂场景模板"""
        result = DataFactoryRunner.debug_run_template(
            template_id=request.data.get('template_id'),
            overrides=request.data.get('overrides') or {},
            context=request.data.get('context') or {},
            test_object_id=request.data.get('test_object_id'),
            test_env=request.data.get('test_env'),
        )
        return ResponseData.success(RESPONSE_MSG_0001, result)

    @action(methods=['post'], detail=False)
    @error_response('system')
    def debug_cleanup(self, request: Request):
        """清理场景模板调试产生的数据"""
        result = DataFactoryCleanup.cleanup_execution(
            request.data.get('execution_id'),
            force_cleanup=True,
            allow_missing=True,
            controlled_retry=True,
        )
        return ResponseData.success(RESPONSE_MSG_0005, result)
