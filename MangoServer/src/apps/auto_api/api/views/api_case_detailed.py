from django.db import transaction
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.viewsets import ViewSet

from src.apps.auto_api.api.serializers.api_case_detailed import ApiCaseDetailedSerializers, ApiCaseDetailedSerializersC
from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum
from src.apps.auto_api.models import ApiCase, ApiCaseDetailed, ApiInfo
from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
from src.apps.auto_api.services.api_case.step import ApiCaseStepService
from src.common.decorators.error_response import error_response
from src.common.responses.model_crud import ModelCRUD
from src.common.responses.response_data import ResponseData
from src.common.responses.response_msg import (
    RESPONSE_MSG_0005, RESPONSE_MSG_0010, RESPONSE_MSG_0011, RESPONSE_MSG_0013, RESPONSE_MSG_0014, RESPONSE_MSG_0210,
)
from src.common.responses.update_audit import ApiUpdateUserCRUDMixin


class ApiCaseDetailedCRUD(ApiUpdateUserCRUDMixin, ModelCRUD):
    model = ApiCaseDetailed
    queryset = ApiCaseDetailed.objects.all()
    serializer_class = ApiCaseDetailedSerializersC
    serializer = ApiCaseDetailedSerializers
    page_permission_key = 'api.case'

    @error_response('api')
    def get(self, request: Request):
        case = ApiCase.objects.get(pk=request.query_params.get('case_id'))
        if not self.has_instance_data_scope_permission(request, case):
            return ResponseData.fail(RESPONSE_MSG_0210)
        rows = self.serializer_class.setup_eager_loading(self.queryset).filter(release__api_case=case)
        release_id = request.query_params.get('release_id')
        rows = (rows.filter(release_id=release_id) if release_id else
                rows.filter(release__status=ApiCaseReleaseStatusEnum.DRAFT.value))
        if api_info_id := request.query_params.get('api_info_id'):
            rows = rows.filter(api_info_id=api_info_id)
        data = self.serializer_class(rows.order_by('case_sort', 'id'), many=True).data
        return ResponseData.success(RESPONSE_MSG_0010, data)

    @error_response('api')
    @transaction.atomic
    def post(self, request: Request):
        data = request.data
        case = ApiCase.objects.get(pk=data.get('case'))
        api_info = ApiInfo.objects.get(pk=data.get('api_info'))
        if not all(self.has_instance_data_scope_permission(request, item) for item in (case, api_info)):
            return ResponseData.fail(RESPONSE_MSG_0210)
        result = ApiCaseStepService.create_step_with_default_parameter(
            case_id=case.id, release_id=data.get('release_id'), api_info_id=api_info.id,
            api_info_release_id=data.get('api_info_release'), case_sort=data.get('case_sort'),
            expected_update_time=data.get('expected_update_time'), operator_id=self.get_operator_id(request),
            execution_config=data.get('execution_config', {}),
        )
        return ResponseData.success(RESPONSE_MSG_0011, {
            **self.serializer(result.step).data, **ApiCaseVersionSelector.identity(result.step.release_id),
        })

    @error_response('api')
    @transaction.atomic
    def put(self, request: Request):
        step = ApiCaseStepService.get_step(request.data.get('id'))
        if not self.has_instance_data_scope_permission(request, step.release.api_case):
            return ResponseData.fail(RESPONSE_MSG_0210)
        serializer = self.serializer(instance=step, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        api_info = values.get('api_info', step.api_info)
        if not self.has_instance_data_scope_permission(request, api_info):
            return ResponseData.fail(RESPONSE_MSG_0210)
        revision = values.get('api_info_release', step.api_info_release)
        result = ApiCaseStepService.update_step(
            step.id, api_info_id=api_info.id, api_info_release_id=revision.id if revision else None,
            execution_config=values.get('execution_config', step.execution_config),
            expected_update_time=request.data.get('expected_update_time'), operator_id=self.get_operator_id(request),
        )
        return ResponseData.success(RESPONSE_MSG_0013, {**result, **ApiCaseVersionSelector.identity(step.release_id)})

    @error_response('api')
    @transaction.atomic
    def delete(self, request: Request):
        step = ApiCaseStepService.get_step(request.query_params.get('id'))
        if not self.has_instance_data_scope_permission(request, step.release.api_case):
            return ResponseData.fail(RESPONSE_MSG_0210)
        ApiCaseStepService.delete_step(
            step.id, expected_update_time=request.query_params.get('expected_update_time'),
            operator_id=self.get_operator_id(request),
        )
        return ResponseData.success(RESPONSE_MSG_0005, ApiCaseVersionSelector.identity(step.release_id))


class ApiCaseDetailedViews(ViewSet):
    @action(methods=['put'], detail=False)
    @error_response('api')
    @transaction.atomic
    def put_case_sort(self, request: Request):
        case = ApiCase.objects.get(pk=request.data.get('case_id'))
        crud = ApiCaseDetailedCRUD()
        if not crud.has_instance_data_scope_permission(request, case):
            return ResponseData.fail(RESPONSE_MSG_0210)
        release_id = request.data.get('release_id')
        ApiCaseStepService.sort_steps(
            case.id, sort_items=request.data.get('case_sort_list') or [], release_id=release_id,
            expected_update_time=request.data.get('expected_update_time'), operator_id=crud.get_operator_id(request),
        )
        return ResponseData.success(RESPONSE_MSG_0013, ApiCaseVersionSelector.identity(release_id))

    @action(methods=['put'], detail=False)
    @error_response('api')
    @transaction.atomic
    def put_refresh_api_info(self, request: Request):
        step = ApiCaseStepService.get_step(request.data.get('id'))
        crud = ApiCaseDetailedCRUD()
        if not crud.has_instance_data_scope_permission(request, step.release.api_case):
            return ResponseData.fail(RESPONSE_MSG_0210)
        ApiCaseStepService.refresh_step_parameters(
            step.id, expected_update_time=request.data.get('expected_update_time'),
            operator_id=crud.get_operator_id(request),
        )
        return ResponseData.success(RESPONSE_MSG_0014, ApiCaseVersionSelector.identity(step.release_id))
