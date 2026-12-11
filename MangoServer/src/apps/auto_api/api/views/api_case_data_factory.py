from django.db import transaction
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.viewsets import ViewSet

from src.apps.auto_api.api.serializers.api_case_data_factory import ApiCaseDataFactorySerializer, \
    ApiCaseDataFactorySerializerC
from src.apps.auto_api.exceptions import (
    AUTO_API_API_CASE_DATA_FACTORY_STATUS_TEMPLATE_REQUIRED,
    AutoApiError,
)
from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum
from src.apps.auto_api.models import ApiCase
from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
from src.apps.data_factory.enums import DataFactoryCaseSourceTypeEnum
from src.apps.data_factory.models import DataFactoryCaseConfig
from src.apps.data_factory.services.assets.case_config import DataFactoryCaseConfigService
from src.apps.data_factory.services.preview.preview import DataFactoryPreviewService
from src.common.decorators.error_response import error_response
from src.common.responses.model_crud import ModelCRUD
from src.common.responses.response_data import ResponseData
from src.common.responses.response_msg import RESPONSE_MSG_0001, RESPONSE_MSG_0005, RESPONSE_MSG_0013, RESPONSE_MSG_0210


# -*- coding: utf-8 -*-
# @Project: 芒果测试平台
# @Description: API用例数据工厂配置视图


class ApiCaseDataFactoryCRUD(ModelCRUD):
    model = DataFactoryCaseConfig
    forced_source_type = DataFactoryCaseSourceTypeEnum.API_CASE.value
    queryset = DataFactoryCaseConfig.objects.filter(source_type=forced_source_type)
    serializer_class = ApiCaseDataFactorySerializerC
    serializer = ApiCaseDataFactorySerializer
    page_permission_key = 'api.case'
    not_matching_str = ModelCRUD.not_matching_str + ['case', 'template', 'source_type', 'source_id']

    def can_access(self, request, case_id):
        case = ApiCase.objects.filter(pk=case_id).first()
        return case is not None and self.has_instance_data_scope_permission(request, case)

    @error_response('api')
    def get(self, request):
        case_id = request.query_params.get('case') or request.query_params.get('source_id')
        if not self.can_access(request, case_id):
            return ResponseData.fail(RESPONSE_MSG_0210)
        queryset = self.serializer_class.setup_eager_loading(self.queryset.filter(
            source_id=case_id, api_case_release__status=ApiCaseReleaseStatusEnum.DRAFT.value,
        )).order_by('sort', 'id')
        return ResponseData.success(RESPONSE_MSG_0001, self.serializer_class(queryset, many=True).data)

    @error_response('api')
    @transaction.atomic
    def post(self, request):
        data = request.data.copy()
        source = data.get('source_id') or data.get('case')
        if not self.can_access(request, source):
            return ResponseData.fail(RESPONSE_MSG_0210)
        config = DataFactoryCaseConfigService.create({
            **data, 'source_type': self.forced_source_type, 'source_id': source,
        }, update_user_id=self.get_request_user_id(request))
        return ResponseData.success(RESPONSE_MSG_0001, {
            **self.serializer(config).data, **ApiCaseVersionSelector.identity(config.api_case_release_id),
        })

    @error_response('api')
    @transaction.atomic
    def put(self, request):
        config = self.queryset.filter(pk=request.data.get('id')).first()
        if not config or not self.can_access(request, config.source_id):
            return ResponseData.fail(RESPONSE_MSG_0210)
        saved = DataFactoryCaseConfigService.update(config.id, request.data, update_user_id=self.get_request_user_id(request))
        return ResponseData.success(RESPONSE_MSG_0013, {
            **self.serializer(saved).data, **ApiCaseVersionSelector.identity(saved.api_case_release_id),
        })

    @error_response('api')
    @transaction.atomic
    def delete(self, request):
        config = self.queryset.filter(pk=request.query_params.get('id')).first()
        if not config or not self.can_access(request, config.source_id):
            return ResponseData.fail(RESPONSE_MSG_0210)
        DataFactoryCaseConfigService.delete_api_config(config, expected_update_time=request.query_params.get(
            'expected_update_time'), operator_id=self.get_request_user_id(request))
        return ResponseData.success(RESPONSE_MSG_0005, ApiCaseVersionSelector.identity(config.api_case_release_id))


class ApiCaseDataFactoryViews(ViewSet):

    @action(methods=['put'], detail=False)
    @error_response('api')
    @transaction.atomic
    def put_case_sort(self, request):
        crud = ApiCaseDataFactoryCRUD()
        items = request.data.get('case_sort_list', [])
        configs = list(crud.queryset.filter(pk__in=[item.get('id') or item.get('config_id') for item in items]))
        if len(configs) != len(items) or any(not crud.can_access(request, item.source_id) for item in configs):
            return ResponseData.fail(RESPONSE_MSG_0210)
        DataFactoryCaseConfigService.sort(crud.forced_source_type, items,
            update_user_id=crud.get_request_user_id(request), expected_update_time=request.data.get('expected_update_time'))
        return ResponseData.success(RESPONSE_MSG_0013,
            ApiCaseVersionSelector.identity(configs[0].api_case_release_id) if configs else None)

    @action(methods=['post'], detail=False)
    @error_response('api')
    def preview(self, request: Request):
        """预览API 用例数据工厂绑定"""
        template_id = request.data.get('template_id')
        if not template_id:
            raise AutoApiError(AUTO_API_API_CASE_DATA_FACTORY_STATUS_TEMPLATE_REQUIRED)
        result = DataFactoryPreviewService.preview_template(
            template_id=template_id,
            overrides=request.data.get('field_overrides') or {},
            context=request.data.get('context') or {},
            test_object_id=request.data.get('test_object_id'),
            test_env=request.data.get('test_env'),
        )
        return ResponseData.success(RESPONSE_MSG_0001, result)
