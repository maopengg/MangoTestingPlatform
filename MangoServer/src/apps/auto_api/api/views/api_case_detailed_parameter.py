# -*- coding: utf-8 -*-
# @Project: 芒果测试平台
# @Description:
# @Time   : 2023-02-17 20:20
# @Author : 毛鹏
import re

from django.db import transaction
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.viewsets import ViewSet

from src.apps.auto_api.api.serializers.api_case_detailed_parameter_mutation import (
    ApiCaseDetailedParameterSerializers,
)
from src.apps.auto_api.exceptions import (
    AUTO_API_API_CASE_DETAILED_PARAMETER_SCENARIO_ASSERTION_PARAMETER_REQUIRED,
    AUTO_API_API_CASE_DETAILED_PARAMETER_SCENARIO_ASSERTION_PARAMETER_EXECUTION_FAILED,
    AutoApiError,
    API_POST_REGEX_RESPONSE_EMPTY,
    API_POST_REGEX_NO_MATCH,
    API_POST_REGEX_INVALID,
)
from src.apps.auto_api.models import ApiCaseDetailed, ApiCaseDetailedParameter
from src.apps.auto_api.schemas.case_schema import (
    merge_scenario_protocol_config,
)
from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
from src.apps.auto_api.services.api_case.mutation_io import ApiCaseParameterMutationService
from src.apps.auto_api.services.api_case.parameter_copy import ApiCaseParameterCopyService
from src.apps.auto_api.services.api_case.schema import ApiCaseScenarioSchemaService
from src.apps.auto_api.services.api_case.step import ApiCaseStepService
from src.apps.auto_api.services.execution.base.assertion_verification import ApiAssertionVerificationService
from src.common.decorators.error_response import error_response
from src.common.responses.json_response import ensure_jsonpath_source, extract_jsonpath_value
from src.common.responses.model_crud import ModelCRUD
from src.common.responses.response_data import ResponseData
from src.common.responses.response_msg import (
    RESPONSE_MSG_0005,
    RESPONSE_MSG_0009,
    RESPONSE_MSG_0024,
    RESPONSE_MSG_0029,
    RESPONSE_MSG_0082,
    RESPONSE_MSG_0135,
    RESPONSE_MSG_0157,
    RESPONSE_MSG_0210,
)
from src.common.responses.update_audit import ApiUpdateUserCRUDMixin, with_update_user


class ApiCaseDetailedParameterCRUD(ApiUpdateUserCRUDMixin, ModelCRUD):
    model = ApiCaseDetailedParameter
    queryset = ApiCaseDetailedParameter.objects.all()
    serializer_class = ApiCaseDetailedParameterSerializers
    serializer = ApiCaseDetailedParameterSerializers
    page_permission_key = 'api.case'
    deprecated_fields = {
        'data',
        'json',
        'file',
        'protocol_type',
        'body_type',
        'mcp_config',
        'grpc_config',
        'protocol_expectation',
        'result_data',
    }

    @error_response('api')
    @transaction.atomic
    def post(self, request: Request):
        data = request.data.copy()
        step = ApiCaseStepService.get_step(data.get('case_detailed'))
        if not self.has_instance_data_scope_permission(request, step.release.api_case):
            return ResponseData.fail(RESPONSE_MSG_0210)
        runtime = ApiCaseStepService.resolve_step_api_runtime(step)
        data.update(params=runtime.params, body_config=runtime.body_config, sse_config=runtime.sse_config)
        result = ApiCaseParameterMutationService.create(
            data, operator_id=self.get_operator_id(request), source='page',
        )
        return ResponseData.success(RESPONSE_MSG_0024, {**result, **ApiCaseVersionSelector.identity(step.release_id)})

    @error_response('api')
    @transaction.atomic
    def put(self, request: Request):
        parameter = self.queryset.select_related('case_detailed__release__api_case').get(pk=request.data.get('id'))
        step = parameter.case_detailed
        if not self.has_instance_data_scope_permission(request, step.release.api_case):
            return ResponseData.fail(RESPONSE_MSG_0210)
        result = ApiCaseParameterMutationService.update(
            parameter.id, request.data, operator_id=self.get_operator_id(request), source='page',
        )
        return ResponseData.success(RESPONSE_MSG_0082, {**result, **ApiCaseVersionSelector.identity(step.release_id)})

    @error_response('api')
    @transaction.atomic
    def delete(self, request: Request):
        ids = set(request.query_params.getlist('id[]'))
        if parameter_id := request.query_params.get('id'):
            ids.add(parameter_id)
        parameters = list(self.queryset.select_related('case_detailed__release__api_case').filter(pk__in=ids))
        if not ids or len(parameters) != len(ids):
            return ResponseData.fail(RESPONSE_MSG_0029)
        if any(not self.has_instance_data_scope_permission(request, item.case_detailed.release.api_case)
               for item in parameters):
            return ResponseData.fail(RESPONSE_MSG_0210)
        ApiCaseStepService.delete_parameters(
            [item.id for item in parameters], expected_update_time=request.query_params.get('expected_update_time'),
            operator_id=self.get_operator_id(request),
        )
        return ResponseData.success(RESPONSE_MSG_0005,
                                    ApiCaseVersionSelector.identity(parameters[0].case_detailed.release_id))


class ApiCaseDetailedParameterViews(ViewSet):
    model = ApiCaseDetailedParameter
    serializer_class = ApiCaseDetailedParameterSerializers

    @action(methods=['post'], detail=False)
    @error_response('api')
    def verify_assertions(self, request: Request):
        """使用指定执行结果验证场景断言"""
        parameter_id = request.data.get('id')
        if parameter_id in [None, '']:
            raise AutoApiError(AUTO_API_API_CASE_DETAILED_PARAMETER_SCENARIO_ASSERTION_PARAMETER_REQUIRED)
        test_env = request.data.get('test_env', 0)
        try:
            parameter_id = int(parameter_id)
            test_env = int(test_env)
        except (TypeError, ValueError) as error:
            raise AutoApiError(
                AUTO_API_API_CASE_DETAILED_PARAMETER_SCENARIO_ASSERTION_PARAMETER_EXECUTION_FAILED) from error
        result = ApiAssertionVerificationService.verify(
            parameter_id,
            request.data.get('assertions') or {},
            test_env=test_env,
        )
        return ResponseData.success((200, '断言验证完成'), result)

    @action(methods=['POST'], detail=False)
    @error_response('api')
    def post_extract_response_after(self, request: Request):
        """测试响应提取表达式"""
        expression = request.data.get('expression')
        _type = request.data.get('type')
        response = request.data.get('response')
        if isinstance(expression, str):
            key = None
            value = expression
        else:
            key = expression.get('key')
            value = expression.get('value')
        if _type == 'jsonpath':
            ensure_jsonpath_source(response)
            if key and key.startswith('$.'):
                key = extract_jsonpath_value(
                    response,
                    key,
                    operation='后置JSONPath测试缓存Key提取',
                )
            value = extract_jsonpath_value(
                response,
                value,
                operation='后置JSONPath测试提取',
                cache_key=key,
            )
            return ResponseData.success(RESPONSE_MSG_0135, data={'key': key, 'value': value})
        else:
            regex_expression = value
            cache_key = key or '未设置'
            if response is None:
                raise AutoApiError(API_POST_REGEX_RESPONSE_EMPTY, value=(cache_key, regex_expression))
            try:
                value = re.findall(regex_expression, response)
            except re.error as error:
                raise AutoApiError(API_POST_REGEX_INVALID,
                                   value=(cache_key, regex_expression, str(error)),
                                   ) from error
            if len(value) <= 0:
                raise AutoApiError(API_POST_REGEX_NO_MATCH,
                                   value=(cache_key, regex_expression, len(response)),
                                   )
            return ResponseData.success(RESPONSE_MSG_0135, data={'key': key, 'value': value})

    @action(methods=['put'], detail=False)
    @error_response('api')
    @transaction.atomic
    def put_auto_schema(self, request):
        """根据执行结果生成场景 JSON Schema 断言"""
        crud = ApiCaseDetailedParameterCRUD()
        parameter = self.model.objects.select_related('case_detailed__release__api_case').get(pk=request.data.get('id'))
        if not crud.has_instance_data_scope_permission(request, parameter.case_detailed.release.api_case):
            return ResponseData.fail(RESPONSE_MSG_0210)
        result = ApiCaseScenarioSchemaService.generate(
            parameter.id, expected_update_time=request.data.get('expected_update_time'),
            operator_id=crud.get_operator_id(request),
            source='page',
        )
        return ResponseData.success(RESPONSE_MSG_0157, {
            'ass_schema': result['ass_schema'], **ApiCaseVersionSelector.identity(parameter.case_detailed.release_id),
        })

    @action(methods=['post'], detail=False)
    @error_response('api')
    @transaction.atomic
    def copy_parameter(self, request: Request):
        """复制 API 用例参数场景"""
        crud = ApiCaseDetailedParameterCRUD()
        source = self.model.objects.select_related('case_detailed__release__api_case').get(pk=request.data.get('id'))
        if not crud.has_instance_data_scope_permission(request, source.case_detailed.release.api_case):
            return ResponseData.fail(RESPONSE_MSG_0210)
        new_parameter = ApiCaseParameterCopyService.copy(
            source.id,
            dict(request.data),
            expected_update_time=request.data.get('expected_update_time'), operator_id=crud.get_operator_id(request),
        )
        return ResponseData.success(
            RESPONSE_MSG_0009,
            {**self.serializer_class(instance=new_parameter).data,
             **ApiCaseVersionSelector.identity(source.case_detailed.release_id)},
        )
