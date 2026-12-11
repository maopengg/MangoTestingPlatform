from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone

from src.apps.auto_api.exceptions import AutoApiError, API_CASE_STEP_PROJECT_MISMATCH, API_VERSION_API_INFO_REVISION_NOT_FOUND
from src.apps.auto_api.exceptions.definitions import API_CASE_VERSION_BINDING_INVALID
from src.apps.auto_api.models import ApiCase, ApiInfo, ApiInfoRelease, ApiCaseDetailed, ApiCaseDetailedParameter
from src.apps.auto_api.enums.info import ApiInfoVersionStatusEnum
from src.apps.auto_api.schemas.recovery import ApiStepExecutionConfig
from src.apps.auto_api.services.api_case.mutation import ApiCaseAggregateMutationService
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService
from src.apps.auto_api.services.api_info.runtime import ApiInfoRuntimeService
from src.apps.auto_api.services.api_info.version import ApiInfoVersionService


@dataclass(frozen=True)
class ApiCaseStepCreateResult:
    step: ApiCaseDetailed
    parameter: ApiCaseDetailedParameter
    api_info_release_id: int | None


class ApiCaseStepService:
    @staticmethod
    def validate_project(case_id, api_info_id):
        project = ApiCase.objects.filter(pk=case_id).values_list('project_product__project_id', flat=True).first()
        api_project = ApiInfo.objects.filter(pk=api_info_id).values_list('project_product__project_id', flat=True).first()
        if project is None or project != api_project:
            raise AutoApiError(API_CASE_STEP_PROJECT_MISMATCH)

    @staticmethod
    def get_step(step_id):
        step = ApiCaseDetailed.objects.select_related('release__api_case', 'api_info_release', 'api_info').filter(pk=step_id).first()
        if step is None:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        return step

    @staticmethod
    def resolve_api_runtime(api_info_id, *, api_info_release_id=None, allow_draft=True):
        if api_info_release_id is None:
            revision = ApiInfoVersionService.resolve_current_published(api_info_id)
        else:
            revision = ApiInfoRelease.objects.filter(pk=api_info_release_id, api_info_id=api_info_id).first()
            if revision is None:
                raise AutoApiError(API_VERSION_API_INFO_REVISION_NOT_FOUND)
        ApiInfoVersionService.verify_version(revision, executable=True)
        if revision.status == ApiInfoVersionStatusEnum.DRAFT.value:
            raise AutoApiError(API_VERSION_API_INFO_REVISION_NOT_FOUND)
        return ApiInfoRuntimeService.resolve_runtime(api_info_id, allow_draft=False, release_id=revision.id), revision.id

    @classmethod
    def resolve_step_api_runtime(cls, step, *, allow_draft=True):
        return cls.resolve_api_runtime(step.api_info_id, api_info_release_id=step.api_info_release_id,
                                       allow_draft=allow_draft)[0]

    @classmethod
    def create_step_with_default_parameter(cls, *, case_id, release_id, api_info_id, case_sort,
            expected_update_time, operator_id=None, api_info_release_id=None, execution_config=None,
            is_test_point=False):
        config = ApiStepExecutionConfig.parse_config(execution_config or {}).model_dump(exclude_defaults=True)

        def create(version):
            cls.validate_project(case_id, api_info_id)
            runtime, resolved_id = cls.resolve_api_runtime(api_info_id, api_info_release_id=api_info_release_id)
            position = case_sort if case_sort is not None else (
                version.steps.order_by('-case_sort').values_list('case_sort', flat=True).first() or 0) + 1
            step = ApiCaseDetailed.objects.create(release=version, api_info_id=api_info_id,
                api_info_release_id=resolved_id, case_sort=position, execution_config=config)
            parameter = ApiCaseDetailedParameter.objects.create(case_detailed=step, name=runtime.name,
                is_test_point=is_test_point, headers=[], params=runtime.params,
                body_config=runtime.body_config, sse_config=runtime.sse_config)
            return ApiCaseStepCreateResult(step, parameter, resolved_id)

        return ApiCaseAggregateMutationService.mutate(case_id, release_id=release_id, action='create_step',
            operation=create, operator_id=operator_id, expected_update_time=expected_update_time)

    @classmethod
    def update_step(cls, step_id, *, api_info_id, api_info_release_id, execution_config,
                    expected_update_time, operator_id=None, source='page'):
        original = cls.get_step(step_id)
        cls.validate_project(original.release.api_case_id, api_info_id)
        config = ApiStepExecutionConfig.parse_config(execution_config).model_dump(exclude_defaults=True)

        def update(version):
            step = version.steps.get(pk=step_id)
            _, resolved_id = cls.resolve_api_runtime(api_info_id, api_info_release_id=api_info_release_id)
            step.api_info_id, step.api_info_release_id = api_info_id, resolved_id
            step.execution_config = config
            step.save(update_fields=['api_info', 'api_info_release', 'execution_config'])
            return {'step_id': step.id, 'execution_config': config}

        return ApiCaseAggregateMutationService.mutate(original.release.api_case_id, release_id=original.release_id,
            action='update_step', operation=update, operator_id=operator_id, expected_update_time=expected_update_time)

    @classmethod
    def configure_recovery(cls, step_id, config, *, expected_update_time, operator_id=None, source='page'):
        step = cls.get_step(step_id)
        return cls.update_step(step_id, api_info_id=step.api_info_id, api_info_release_id=step.api_info_release_id,
            execution_config=config, expected_update_time=expected_update_time, operator_id=operator_id)

    @classmethod
    def delete_step(cls, step_id, *, expected_update_time, operator_id=None, source='page'):
        step = cls.get_step(step_id)
        count = step.parameters.count()

        def delete(version):
            if any(rule.get('trigger_step_key') == f'step-{step_id}'
                   for rule in [*version.resource_cleanup, *version.callback_checks]):
                raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
            version.steps.get(pk=step_id).delete()

        ApiCaseAggregateMutationService.mutate(step.release.api_case_id, release_id=step.release_id,
            action='delete_step', operation=delete, operator_id=operator_id, expected_update_time=expected_update_time)
        return {'case_id': step.release.api_case_id, 'step_id': step_id, 'deleted_parameter_count': count}

    @classmethod
    def delete_parameters(cls, parameter_ids, *, expected_update_time, operator_id=None, source='page'):
        ids = list(dict.fromkeys(parameter_ids))
        parameters = list(ApiCaseDetailedParameter.objects.filter(pk__in=ids).select_related('case_detailed__release'))
        releases = {parameter.case_detailed.release_id for parameter in parameters}
        if not ids or len(parameters) != len(ids) or len(releases) != 1:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        release = parameters[0].case_detailed.release
        def delete(_version):
            for parameter in ApiCaseDetailedParameter.objects.filter(pk__in=ids):
                parameter.delete()

        ApiCaseAggregateMutationService.mutate(release.api_case_id, release_id=release.id, action='delete_parameter',
            operation=delete,
            operator_id=operator_id, expected_update_time=expected_update_time)
        return {'case_id': release.api_case_id, 'deleted_parameter_ids': ids, 'deleted_count': len(ids)}

    @classmethod
    def sort_steps(cls, case_id, sort_items, *, release_id, expected_update_time, operator_id=None, source='page'):
        try:
            sort_items = [{'id': int(item['id']), 'case_sort': int(item['case_sort'])} for item in sort_items]
        except (TypeError, KeyError, ValueError) as error:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID) from error
        ids = [item['id'] for item in sort_items]
        if not ids or len(ids) != len(set(ids)):
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)

        def sort(version):
            steps = {step.id: step for step in version.steps.filter(pk__in=ids)}
            if len(steps) != len(ids):
                raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
            for item in sort_items:
                steps[item['id']].case_sort = item['case_sort']
            ApiCaseDetailed.objects.bulk_update(steps.values(), ['case_sort'])

        ApiCaseAggregateMutationService.mutate(case_id, release_id=release_id, action='sort_steps', operation=sort,
            operator_id=operator_id, expected_update_time=expected_update_time)
        return sort_items

    @classmethod
    def refresh_step_parameters(cls, step_id, *, expected_update_time, operator_id=None, source='page'):
        step = cls.get_step(step_id)

        def refresh(version):
            runtime = cls.resolve_step_api_runtime(step)
            return ApiCaseDetailedParameter.objects.filter(case_detailed_id=step_id).update(
                params=runtime.params, body_config=runtime.body_config, sse_config=runtime.sse_config,
                update_time=timezone.now())

        return ApiCaseAggregateMutationService.mutate(step.release.api_case_id, release_id=step.release_id,
            action='refresh_api_info', operation=refresh, operator_id=operator_id,
            expected_update_time=expected_update_time, refresh_case_flow=False)
