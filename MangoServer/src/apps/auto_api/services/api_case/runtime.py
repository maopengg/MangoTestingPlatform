from copy import deepcopy
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum as VersionStatus
from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.exceptions.definitions import API_CASE_VERSION_BINDING_INVALID
from src.apps.auto_api.models import ApiCase, ApiCaseDetailed, ApiCaseDetailedParameter
from src.apps.auto_api.schemas.case_version import CASE_VERSION_CONFIG_FIELDS
from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
from src.apps.auto_api.services.api_info.runtime import ApiInfoRuntimeService
from src.apps.auto_api.services.api_info.version import ApiInfoVersionService
from src.apps.auto_api.services.configuration.version import ApiConfigSnapshotService
from src.apps.auto_api.schemas.recovery import ApiStepExecutionConfig


@dataclass(frozen=True)
class ApiCaseExecutionAggregate:
    version_id: int
    api_case: ApiCase
    steps: tuple[ApiCaseDetailed, ...]
    api_revision_dependencies: tuple[dict, ...]
    data_factory_configs: tuple[dict, ...]
    _parameters_by_step: Mapping[int, tuple[ApiCaseDetailedParameter, ...]]

    def parameters_for_step(self, step):
        return self._parameters_by_step.get(step.id, ())

    def data_factory_configs_for(self, source_type, source_id):
        return tuple(deepcopy(config) for config in self.data_factory_configs
                     if config.get('source_type') == source_type and config.get('source_id') == source_id)


class ApiCaseRuntimeService:
    @staticmethod
    def current_case_config(case_id, project_product_id=None):
        version = ApiCaseVersionSelector.versions().filter(api_case_id=case_id, status=VersionStatus.DRAFT.value).first()
        if version is None:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        return {field: deepcopy(getattr(version, field)) for field in CASE_VERSION_CONFIG_FIELDS}

    @staticmethod
    def apply_case_execution_config(case, config):
        for field in CASE_VERSION_CONFIG_FIELDS:
            setattr(case, field, deepcopy(config[field]))
        return case

    @classmethod
    def load(cls, version_id, *, allow_draft=False):
        version = ApiCaseVersionSelector.versions().filter(pk=version_id).first()
        if version is None or (version.status == VersionStatus.DRAFT.value and not allow_draft):
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        case = deepcopy(version.api_case)
        cls.apply_case_execution_config(case, {field: getattr(version, field) for field in CASE_VERSION_CONFIG_FIELDS})
        steps, parameters_by_step, dependencies = [], {}, []
        for original in version.steps.all():
            step = deepcopy(original)
            execution = ApiStepExecutionConfig.parse_config(step.execution_config)
            if execution.case_headers_empty:
                case._revision_front_headers = {}
            revision = step.api_info_release
            if revision is None and allow_draft:
                revision = ApiInfoVersionService.resolve_current_published(step.api_info_id)
            if revision is None or revision.api_info_id != step.api_info_id:
                raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
            ApiInfoVersionService.verify_version(revision, executable=True)
            config = ApiInfoRuntimeService.version_configuration(revision, materialize_descriptors=True)
            step.api_info = ApiInfoRuntimeService.apply_payload(deepcopy(step.api_info), config)
            step.status = 2
            step.error_message = None
            steps.append(step)
            parameters = tuple(deepcopy(parameter) for parameter in original.parameters.all())
            for parameter in parameters:
                if parameter.pk in execution.empty_header_scenario_ids:
                    parameter._revision_headers = {}
            parameters_by_step[step.id] = parameters
            dependencies.append({'step_key': f'step-{step.id}', 'api_info_id': step.api_info_id,
                                 'api_info_release_id': revision.id})
        configs = tuple(ApiConfigSnapshotService.serialize_model(config)
                        for config in version.factory_configs.all().order_by('source_type', 'source_id', 'sort', 'id'))
        return ApiCaseExecutionAggregate(version.id, case, tuple(steps), tuple(dependencies), configs,
                                         MappingProxyType(parameters_by_step))
