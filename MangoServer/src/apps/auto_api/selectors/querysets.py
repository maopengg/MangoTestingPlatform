from django.db.models import F, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from src.apps.auto_api.enums.info import ApiInfoVersionStatusEnum
from src.apps.auto_api.enums.execution_trace import ApiCaseTraceStatus

from src.apps.auto_api.models import (
    ApiAuthConfig,
    ApiCase,
    ApiCaseDetailed,
    ApiCaseDetailedParameter,
    ApiCaseExecutionTrace,
    ApiCaseRelease,
    ApiHeaders,
    ApiInfo,
    ApiInfoGrpcConfig,
    ApiInfoMcpConfig,
    ApiInfoRelease,
    ApiPublic,
    GrpcMethodDefinition,
    GrpcServiceDefinition,
    ModuleCoverageCase,
    ModuleCoverageCaseSnapshot,
    ModuleCoverageInterfaceSnapshot,
    ModuleCoverageModuleInterface,
    ModuleCoverageScan,
)


class ApiQuerySelector:
    @staticmethod
    def current_published_info_releases():
        return ApiInfoRelease.objects.filter(status=ApiInfoVersionStatusEnum.PUBLISHED.value)

    @staticmethod
    def current_published_case_releases():
        from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum

        return ApiCaseRelease.objects.filter(status=ApiCaseReleaseStatusEnum.PUBLISHED.value)

    @staticmethod
    def data_factory_template_release_references(template_id, *, using='default'):
        from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum

        releases = ApiCaseRelease.objects.using(using).filter(factory_configs__template_id=template_id, status__in=[
            ApiCaseReleaseStatusEnum.PUBLISHED.value,
            ApiCaseReleaseStatusEnum.PREPUBLISHED.value,
            ApiCaseReleaseStatusEnum.DEPRECATED.value,
        ])
        return list(releases.values('id', 'api_case_id', 'version_no', 'status').distinct())

    @staticmethod
    def api_auth_config():
        return ApiAuthConfig.objects.all()

    @staticmethod
    def api_case():
        return ApiCase.objects.all()

    @staticmethod
    def api_case_detailed():
        return ApiCaseDetailed.objects.all()

    @staticmethod
    def api_case_detailed_parameter():
        return ApiCaseDetailedParameter.objects.all()

    @staticmethod
    def api_case_execution_trace():
        return ApiCaseExecutionTrace.objects.all()

    @staticmethod
    def deletable_case_trace_condition():
        return (
            Q(status__in=(ApiCaseTraceStatus.SUCCESS, ApiCaseTraceStatus.FAIL, ApiCaseTraceStatus.SKIP))
            & (Q(summary__review_required=False) | Q(summary__review_required__isnull=True))
        )

    @staticmethod
    def api_case_release():
        return ApiCaseRelease.objects.all()

    @staticmethod
    def api_case_versions():
        return ApiCaseRelease.objects.all()

    @staticmethod
    def api_headers():
        return ApiHeaders.objects.all()

    @staticmethod
    def api_info():
        return ApiInfo.objects.all()

    @staticmethod
    def api_info_grpc_config():
        return ApiInfoGrpcConfig.objects.all()


    @staticmethod
    def api_info_mcp_config():
        return ApiInfoMcpConfig.objects.all()

    @staticmethod
    def api_info_release():
        return ApiInfoRelease.objects.all()

    @staticmethod
    def api_public():
        return ApiPublic.objects.all()

    @staticmethod
    def auth_public_variable_options(project_product_id, test_env):
        from src.common.utils.environment_scope import test_envs_query
        return ApiPublic.objects.filter(project_product_id=project_product_id).filter(
            test_envs_query(test_env),
        ).order_by('id')

    @staticmethod
    def grpc_method_definition():
        return GrpcMethodDefinition.objects.all()

    @staticmethod
    def grpc_service_definition():
        return GrpcServiceDefinition.objects.all()

    @staticmethod
    def module_coverage_case():
        return ModuleCoverageCase.objects.select_related(
            'api_case', 'api_case_release', 'current_snapshot__interface_snapshot__api_info',
            'current_snapshot__interface_snapshot__api_info',
        )

    @staticmethod
    def module_coverage_case_snapshot():
        return ModuleCoverageCaseSnapshot.objects.all()

    @staticmethod
    def module_coverage_interface_snapshot():
        return ModuleCoverageInterfaceSnapshot.objects.select_related('api_info', 'api_info')

    @staticmethod
    def with_coverage_request_definition(queryset):
        draft = ApiInfoRelease.objects.filter(api_info_id=OuterRef('api_info_id'),
            status=ApiInfoVersionStatusEnum.DRAFT.value)
        return queryset.annotate(
            definition_method=Subquery(draft.values('http_config__method')[:1]),
            definition_url=Subquery(draft.values('url')[:1]),
        )

    @staticmethod
    def module_coverage_module_interface():
        return ModuleCoverageModuleInterface.objects.all()

    @staticmethod
    def module_coverage_scan():
        return ModuleCoverageScan.objects.all()
