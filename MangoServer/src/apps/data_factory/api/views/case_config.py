from django.db import transaction
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.viewsets import ViewSet

from src.apps.data_factory.api.serializers.case_config import DataFactoryCaseConfigSerializerC
from src.apps.data_factory.api.serializers.mutations import DataFactoryCaseConfigSerializer
from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum
from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
from src.apps.auto_api.selectors.querysets import ApiQuerySelector
from src.apps.data_factory.exceptions import (
    DATA_FACTORY_CASE_CONFIG_CASE_TYPE_REQUIRED,
    DATA_FACTORY_CASE_CONFIG_CASE_TYPE_REQUIRED_CODE_CASE_TYPE_REQUIRED,
    DATA_FACTORY_CASE_CONFIG_STATUS_TEMPLATE_REQUIRED,
    DataFactoryError,
)
from src.apps.data_factory.models import DataFactoryCaseConfig
from src.apps.data_factory.services.assets.case_config import DataFactoryCaseConfigService
from src.apps.data_factory.services.preview.configuration_preview import DataFactoryConfigurationPreviewService
from src.apps.data_factory.services.preview.preview import DataFactoryPreviewService
from src.common.decorators.error_response import error_response
from src.common.responses.model_crud import ModelCRUD
from src.common.responses.response_data import ResponseData
from src.common.responses.response_msg import RESPONSE_MSG_0001, RESPONSE_MSG_0005, RESPONSE_MSG_0013, RESPONSE_MSG_0210


# -*- coding: utf-8 -*-
# @Project: 芒果测试平台
# @Description: 数据工厂用例配置视图


class DataFactoryCaseConfigCRUD(ModelCRUD):
    model = DataFactoryCaseConfig
    queryset = DataFactoryCaseConfig.objects.all()
    serializer_class = DataFactoryCaseConfigSerializerC
    serializer = DataFactoryCaseConfigSerializer
    page_permission_key = 'data_factory.template'
    not_matching_str = ModelCRUD.not_matching_str + ['template']
    forced_source_type = None

    def can_access_api_source(self, request, source_type, source_id):
        case_id = DataFactoryCaseConfigService.api_case_id(source_type, source_id)
        case = ApiQuerySelector.api_case().filter(pk=case_id).first()
        return case is not None and self.has_instance_data_scope_permission(request, case)

    @error_response('system')
    @transaction.atomic
    def post(self, request):
        data = request.data.copy()
        source_type = self.forced_source_type or int(data.get('source_type') or 0)
        if source_type not in DataFactoryCaseConfigService.API_SOURCE_TYPES:
            return super().post(request)
        if not self.can_access_api_source(request, source_type, data.get('source_id') or data.get('case')):
            return ResponseData.fail(RESPONSE_MSG_0210)
        data = {**data, 'source_type': source_type}
        config = DataFactoryCaseConfigService.create(data, update_user_id=self.get_request_user_id(request))
        return ResponseData.success(RESPONSE_MSG_0001, {
            **self.serializer(config).data, **ApiCaseVersionSelector.identity(config.api_case_release_id),
        })

    @error_response('system')
    @transaction.atomic
    def put(self, request):
        config = self.queryset.filter(pk=request.data.get('id')).first()
        if config is None or config.source_type not in DataFactoryCaseConfigService.API_SOURCE_TYPES:
            if (self.forced_source_type
                    or str(request.data.get('source_type')) in set(map(str, DataFactoryCaseConfigService.API_SOURCE_TYPES))
                    or request.data.get('api_case_release')):
                return ResponseData.fail(RESPONSE_MSG_0210)
            return super().put(request)
        if not self.can_access_api_source(request, config.source_type, config.source_id):
            return ResponseData.fail(RESPONSE_MSG_0210)
        saved = DataFactoryCaseConfigService.update(config.id, request.data, update_user_id=self.get_request_user_id(request))
        return ResponseData.success(RESPONSE_MSG_0013, {
            **self.serializer(saved).data, **ApiCaseVersionSelector.identity(saved.api_case_release_id),
        })

    @error_response('system')
    @transaction.atomic
    def delete(self, request):
        ids = list(request.query_params.getlist('id[]'))
        if request.query_params.get('id'):
            ids.append(request.query_params['id'])
        configs = list(self.queryset.filter(pk__in=ids, source_type__in=DataFactoryCaseConfigService.API_SOURCE_TYPES))
        if not configs:
            if self.forced_source_type:
                return ResponseData.fail(RESPONSE_MSG_0210)
            return super().delete(request)
        if len(ids) != 1 or len(configs) != 1:
            raise DataFactoryError(DATA_FACTORY_CASE_CONFIG_CASE_TYPE_REQUIRED)
        config = configs[0]
        if not self.can_access_api_source(request, config.source_type, config.source_id):
            return ResponseData.fail(RESPONSE_MSG_0210)
        DataFactoryCaseConfigService.delete_api_config(config,
            expected_update_time=request.query_params.get('expected_update_time'),
            operator_id=self.get_request_user_id(request))
        return ResponseData.success(RESPONSE_MSG_0005, ApiCaseVersionSelector.identity(config.api_case_release_id))

    @error_response('system')
    def get(self, request: Request):
        """获取用例数据工厂绑定列表或指定记录"""
        source_type = self.forced_source_type or request.query_params.get('source_type')
        source_id = request.query_params.get('source_id') or request.query_params.get('case')
        if not source_type:
            raise DataFactoryError(DATA_FACTORY_CASE_CONFIG_CASE_TYPE_REQUIRED)
        queryset = DataFactoryCaseConfig.objects.filter(source_type=source_type)
        if int(source_type) in DataFactoryCaseConfigService.API_SOURCE_TYPES:
            if not self.can_access_api_source(request, int(source_type), source_id):
                return ResponseData.fail(RESPONSE_MSG_0210)
            queryset = queryset.filter(api_case_release__status=ApiCaseReleaseStatusEnum.DRAFT.value)
        if source_id:
            queryset = queryset.filter(source_id=source_id)
        queryset = DataFactoryCaseConfigSerializerC.setup_eager_loading(queryset).order_by('sort', 'id')
        return ResponseData.success(
            RESPONSE_MSG_0001,
            DataFactoryCaseConfigSerializerC(instance=queryset, many=True).data,
            queryset.count(),
        )


class DataFactoryCaseConfigViews(ViewSet):
    forced_source_type = None

    @action(methods=['put'], detail=False)
    @error_response('system')
    @transaction.atomic
    def put_case_sort(self, request: Request):
        """调整用例数据工厂绑定的执行顺序"""
        source_type = self.forced_source_type or request.data.get('source_type')
        if not source_type:
            raise DataFactoryError(DATA_FACTORY_CASE_CONFIG_CASE_TYPE_REQUIRED_CODE_CASE_TYPE_REQUIRED)
        items = request.data.get('case_sort_list', [])
        api_source = int(source_type) in DataFactoryCaseConfigService.API_SOURCE_TYPES
        configs = list(DataFactoryCaseConfig.objects.filter(
            pk__in=[item.get('id') or item.get('config_id') for item in items], source_type=source_type,
        )) if api_source else []
        if api_source and (len(configs) != len(items) or any(
                not DataFactoryCaseConfigCRUD().can_access_api_source(request, item.source_type, item.source_id)
                for item in configs)):
            return ResponseData.fail(RESPONSE_MSG_0210)
        DataFactoryCaseConfigService.sort(
            int(source_type),
            items,
            update_user_id=request.user.get("id") if isinstance(request.user, dict) else None,
            source="page",
            expected_update_time=request.data.get('expected_update_time'),
        )
        return ResponseData.success(RESPONSE_MSG_0013,
            ApiCaseVersionSelector.identity(configs[0].api_case_release_id) if configs else None)

    @action(methods=['post'], detail=False)
    @error_response('system')
    def preview(self, request: Request):
        """预览用例数据工厂绑定"""
        template_id = request.data.get('template_id')
        if not template_id:
            raise DataFactoryError(DATA_FACTORY_CASE_CONFIG_STATUS_TEMPLATE_REQUIRED)
        if request.data.get('preview_mode') == 'configuration':
            result = DataFactoryConfigurationPreviewService.preview(
                template_id, request.data.get('field_overrides'), request.data.get('context'),
            )
            return ResponseData.success(RESPONSE_MSG_0001, result)
        result = DataFactoryPreviewService.preview_template(
            template_id=template_id,
            overrides=request.data.get('field_overrides') or {},
            context=request.data.get('context') or {},
            test_object_id=request.data.get('test_object_id'),
            test_env=request.data.get('test_env'),
        )
        return ResponseData.success(RESPONSE_MSG_0001, result)
