from rest_framework.request import Request
from rest_framework.viewsets import ViewSet
from src.apps.auto_api.api.serializers.api_info_version import ApiInfoVersionSerializer, ApiInfoVersionDetailSerializer
from src.apps.auto_api.models import ApiInfo, ApiInfoRelease
from src.apps.auto_api.selectors.info_version import ApiInfoVersionSelector
from src.apps.auto_api.services.api_info.version import ApiInfoVersionService
from src.apps.user.services.authorization.permission import PermissionMenuService, ProjectProductScopeService
from src.common.decorators.error_response import error_response
from src.common.responses.response_data import ResponseData
from src.common.responses.response_msg import RESPONSE_MSG_0001, RESPONSE_MSG_0002, RESPONSE_MSG_0158, RESPONSE_MSG_0210

class ApiInfoVersionScopeMixin:

    @staticmethod
    def request_user(request: Request):
        """获取当前请求用户"""
        return getattr(getattr(request, 'user', None), 'user_obj', None)

    @classmethod
    def has_project_product_scope(cls, request: Request, project_product_id) -> bool:
        """检查当前用户的项目产品范围"""
        user = cls.request_user(request)
        if user is None or PermissionMenuService.is_effective_super_admin(user):
            return True
        try:
            return ProjectProductScopeService.has_project_product(user, int(project_product_id))
        except (TypeError, ValueError):
            return False

    @classmethod
    def has_info_scope(cls, request: Request, api_info_id: int) -> bool:
        """检查当前用户对 API 接口的访问范围"""
        product_id = ApiInfo.objects.filter(id=api_info_id).values_list('project_product_id', flat=True).first()
        return cls.has_project_product_scope(request, product_id)

    @classmethod
    def has_revision_scope(cls, request: Request, revision: ApiInfoRelease) -> bool:
        """检查当前用户对接口修订的访问范围"""
        return cls.has_info_scope(request, revision.api_info_id)

    @staticmethod
    def operator_id(request: Request) -> int | None:
        """获取当前操作用户 ID"""
        user = getattr(request, 'user', None)
        if isinstance(user, dict):
            return user.get('id')
        return getattr(getattr(user, 'user_obj', None), 'id', None)



class ApiInfoVersionViews(ApiInfoVersionScopeMixin, ViewSet):
    model = ApiInfoRelease
    serializer_class = ApiInfoVersionSerializer

    @error_response('api')
    def list(self, request):
        api_info_id = request.query_params.get('api_info_id')
        if not api_info_id:
            return ResponseData.fail(RESPONSE_MSG_0158)
        if not self.has_info_scope(request, api_info_id):
            return ResponseData.fail(RESPONSE_MSG_0210)
        versions = ApiInfoVersionSelector.versions().filter(api_info_id=api_info_id).order_by('-id')
        return ResponseData.success(RESPONSE_MSG_0001, self.serializer_class(versions, many=True).data, versions.count())

    @error_response('api')
    def version_detail(self, request):
        version = ApiInfoVersionSelector.versions().filter(pk=request.query_params.get('id')).first()
        if version is None:
            return ResponseData.fail(RESPONSE_MSG_0158)
        if not self.has_info_scope(request, version.api_info_id):
            return ResponseData.fail(RESPONSE_MSG_0210)
        return ResponseData.success(RESPONSE_MSG_0001, ApiInfoVersionDetailSerializer(version).data)

    def allowed(self, request, *, data=None):
        api_info_id = (request.data if data is None else data).get('api_info_id')
        if not api_info_id:
            return ResponseData.fail(RESPONSE_MSG_0158)
        if not self.has_info_scope(request, api_info_id):
            return ResponseData.fail(RESPONSE_MSG_0210)
        return None

    @error_response('api')
    def freeze(self, request):
        denied = self.allowed(request)
        if denied is not None:
            return denied
        version = ApiInfoVersionService.record_current(int(request.data['api_info_id']), operator_id=self.operator_id(request))
        return ResponseData.success(RESPONSE_MSG_0002, self.serializer_class(version).data)

    @error_response('api')
    def checkout(self, request):
        denied = self.allowed(request)
        if denied is not None:
            return denied
        release_id = request.data.get('release_id')
        if not release_id:
            return ResponseData.fail(RESPONSE_MSG_0158)
        ApiInfoVersionService.checkout_to_editing(int(request.data['api_info_id']), int(release_id),
                                                operator_id=self.operator_id(request))
        return ResponseData.success(RESPONSE_MSG_0002, {'api_info_id': int(request.data['api_info_id'])})

    @error_response('api')
    def publish(self, request):
        denied = self.allowed(request)
        if denied is not None:
            return denied
        release_id = request.data.get('release_id')
        if not release_id:
            return ResponseData.fail(RESPONSE_MSG_0158)
        version = ApiInfoVersionService.publish(int(request.data['api_info_id']), int(release_id),
                                                publisher_id=self.operator_id(request))
        return ResponseData.success(RESPONSE_MSG_0002, self.serializer_class(version).data)

    @error_response('api')
    def delete_version(self, request):
        data = request.data or request.query_params
        denied = self.allowed(request, data=data)
        if denied is not None:
            return denied
        release_id = data.get('release_id')
        if not release_id:
            return ResponseData.fail(RESPONSE_MSG_0158)
        result = ApiInfoVersionService.delete_version(int(data['api_info_id']), int(release_id))
        return ResponseData.success(RESPONSE_MSG_0002, result)
