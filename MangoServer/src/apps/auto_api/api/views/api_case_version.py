from django.db import transaction
from django.db.models import Case, IntegerField, Value, When
from rest_framework.viewsets import ViewSet

from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum as VersionStatus
from src.apps.auto_api.api.serializers.api_case_version import (
    ApiCaseBatchApprovalCommand, ApiCaseBatchReviewQuery, ApiCaseTestPointCommand, ApiCaseVersionCommand,
    ApiCaseVersionDetailQuery, ApiCaseVersionQuery, ApiCaseVersionSerializer,
)
from src.apps.auto_api.models import ApiCase
from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService
from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.exceptions.definitions import API_CASE_VERSION_BINDING_INVALID
from src.apps.user.services.authorization.permission import PermissionMenuService, ProjectProductScopeService
from src.common.decorators.error_response import error_response
from src.common.responses.response_data import ResponseData
from src.common.responses.response_msg import RESPONSE_MSG_0001, RESPONSE_MSG_0002, RESPONSE_MSG_0210


class ApiCaseVersionScopeMixin:
    @staticmethod
    def operator_id(request):
        return getattr(getattr(request.user, 'user_obj', None), 'id', None)

    @staticmethod
    def has_case_scope(request, case_id):
        user = getattr(request.user, 'user_obj', None)
        if user is None:
            return False
        if PermissionMenuService.is_effective_super_admin(user):
            return True
        product = ApiCase.objects.filter(pk=case_id).values_list('project_product_id', flat=True).first()
        return product is not None and ProjectProductScopeService.has_project_product(user, product)

    def command(self, request):
        serializer = ApiCaseVersionCommand(data=request.data if request.method != 'DELETE' or request.data
                                          else request.query_params)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @staticmethod
    def present(version_id):
        version = ApiCaseVersionSelector.versions().get(pk=version_id)
        return ApiCaseVersionSerializer(version).data


class ApiCaseVersionViews(ApiCaseVersionScopeMixin, ViewSet):
    @error_response('api')
    @transaction.atomic
    def update_test_point(self, request):
        serializer = ApiCaseTestPointCommand(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        if not self.has_case_scope(request, values['case_id']):
            return ResponseData.fail(RESPONSE_MSG_0210)
        parameter = ApiCaseVersionService.set_test_point(**values, operator_id=self.operator_id(request))
        identity = ApiCaseVersionSelector.identity(values['release_id'])
        return ResponseData.success(RESPONSE_MSG_0002, {
            **identity, 'parameter_id': parameter.id, 'is_test_point': parameter.is_test_point,
        })

    @error_response('api')
    def list(self, request):
        serializer = ApiCaseVersionQuery(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if not self.has_case_scope(request, data['case_id']):
            return ResponseData.fail(RESPONSE_MSG_0210)
        query = ApiCaseVersionSelector.versions().filter(api_case_id=data['case_id']).annotate(
            display_priority=Case(
                When(status=VersionStatus.DRAFT.value, then=Value(0)),
                When(status=VersionStatus.PREPUBLISHED.value, then=Value(1)),
                When(status=VersionStatus.PUBLISHED.value, then=Value(2)),
                default=Value(3), output_field=IntegerField(),
            )
        ).order_by('display_priority', '-id')
        start = (data['page'] - 1) * data['pageSize']
        return ResponseData.success(RESPONSE_MSG_0001,
            ApiCaseVersionSerializer(query[start:start + data['pageSize']], many=True).data, query.count())

    @error_response('api')
    def version_detail(self, request):
        serializer = ApiCaseVersionDetailQuery(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        version = ApiCaseVersionSelector.versions().get(pk=serializer.validated_data['id'])
        if not self.has_case_scope(request, version.api_case_id):
            return ResponseData.fail(RESPONSE_MSG_0210)
        return ResponseData.success(RESPONSE_MSG_0001,
            {**ApiCaseVersionSerializer(version).data, **ApiCaseVersionSelector.configuration(version),
             'expected_update_time': version.api_case.update_time.isoformat()})

    @error_response('api')
    def create_draft(self, request):
        values = self.command(request)
        if not self.has_case_scope(request, values['case_id']):
            return ResponseData.fail(RESPONSE_MSG_0210)
        version = ApiCaseVersionService.create_draft(values['case_id'], operator_id=self.operator_id(request),
            expected_update_time=values['expected_update_time'])
        return ResponseData.success(RESPONSE_MSG_0002, self.present(version.id))

    @error_response('api')
    @transaction.atomic
    def freeze(self, request):
        values = self.command(request)
        if not self.has_case_scope(request, values['case_id']):
            return ResponseData.fail(RESPONSE_MSG_0210)
        case = ApiCaseVersionService.lock_case(values['case_id'])
        ApiCaseVersionService.check_expected(case, values['expected_update_time'])
        version = ApiCaseVersionService.freeze(case.id, operator_id=self.operator_id(request))
        return ResponseData.success(RESPONSE_MSG_0002, self.present(version.id))

    @error_response('api')
    def checkout(self, request):
        values = self.command(request)
        if not self.has_case_scope(request, values['case_id']):
            return ResponseData.fail(RESPONSE_MSG_0210)
        if 'release_id' not in values:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        version = ApiCaseVersionService.checkout_to_editing(**values, operator_id=self.operator_id(request))
        return ResponseData.success(RESPONSE_MSG_0002, self.present(version.id))

    @error_response('api')
    def delete_version(self, request):
        values = self.command(request)
        if not self.has_case_scope(request, values['case_id']):
            return ResponseData.fail(RESPONSE_MSG_0210)
        if 'release_id' not in values:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        result = ApiCaseVersionService.delete_version(**values, operator_id=self.operator_id(request))
        return ResponseData.success(RESPONSE_MSG_0002, result)


class ApiCaseReleaseViews(ApiCaseVersionScopeMixin, ViewSet):
    @error_response('api')
    def unpublish(self, request):
        values = self.command(request)
        if not self.has_case_scope(request, values['case_id']):
            return ResponseData.fail(RESPONSE_MSG_0210)
        if 'release_id' not in values:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        with transaction.atomic():
            case = ApiCaseVersionService.lock_case(values['case_id'])
            ApiCaseVersionService.check_expected(case, values['expected_update_time'])
            version = ApiCaseVersionService.unpublish(case.id, values['release_id'], operator_id=self.operator_id(request))
        return ResponseData.success(RESPONSE_MSG_0002, self.present(version.id))


class ApiCasePrepublicationViews(ApiCaseVersionScopeMixin, ViewSet):
    @error_response('api')
    def submit(self, request):
        values = self.command(request)
        if not self.has_case_scope(request, values['case_id']):
            return ResponseData.fail(RESPONSE_MSG_0210)
        if 'release_id' not in values:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        version = ApiCaseVersionService.submit_prepublication(**values, operator_id=self.operator_id(request))
        return ResponseData.success(RESPONSE_MSG_0002, self.present(version.id))

    def transition(self, request, operation):
        values = self.command(request)
        if not self.has_case_scope(request, values['case_id']):
            return ResponseData.fail(RESPONSE_MSG_0210)
        with transaction.atomic():
            case = ApiCaseVersionService.lock_case(values['case_id'])
            ApiCaseVersionService.check_expected(case, values['expected_update_time'])
            version = operation(case.id, operator_id=self.operator_id(request))
        return ResponseData.success(RESPONSE_MSG_0002, self.present(version.id))

    @error_response('api')
    def approve(self, request):
        return self.transition(request, ApiCaseVersionService.approve_prepublication)

    @error_response('api')
    def approve_batch(self, request):
        serializer = ApiCaseBatchApprovalCommand(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = getattr(request.user, 'user_obj', None)
        if user is None:
            return ResponseData.fail(RESPONSE_MSG_0210)
        unrestricted = (PermissionMenuService.is_effective_super_admin(user)
                        or ProjectProductScopeService.can_view_all_project_data(user))
        allowed_products = None if unrestricted else ProjectProductScopeService.project_product_ids_for_user(user)
        versions = ApiCaseVersionService.approve_prepublication_batch(
            serializer.validated_data['cases'], operator_id=user.id, allowed_products=allowed_products,
        )
        return ResponseData.success(RESPONSE_MSG_0002, [
            {'case_id': version.api_case_id, 'release_id': version.id, 'version_no': version.version_no}
            for version in versions
        ])

    @error_response('api')
    def revert(self, request):
        return self.transition(request, ApiCaseVersionService.revert_prepublication)

    @error_response('api')
    def review(self, request):
        serializer = ApiCaseVersionQuery(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        case_id = serializer.validated_data['case_id']
        if not self.has_case_scope(request, case_id):
            return ResponseData.fail(RESPONSE_MSG_0210)
        from src.apps.auto_api.selectors.publication_review import ApiPublicationReviewSelector
        return ResponseData.success(RESPONSE_MSG_0001, ApiPublicationReviewSelector.review(case_id, self.operator_id(request)))

    @error_response('api')
    def review_batch(self, request):
        serializer = ApiCaseBatchReviewQuery(data={'case_ids': request.query_params.get('case_ids', '').split(',')})
        serializer.is_valid(raise_exception=True)
        from src.apps.auto_api.selectors.publication_review import ApiPublicationReviewSelector
        user = getattr(request.user, 'user_obj', None)
        if user is None:
            return ResponseData.fail(RESPONSE_MSG_0210)
        return ResponseData.success(RESPONSE_MSG_0001, ApiPublicationReviewSelector.review_batch(
            serializer.validated_data['case_ids'], user=user,
        ))
