"""HTTP 与 MCP 共用的主 Case、草稿配置和场景写入口。"""
from django.db import transaction

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.exceptions.definitions import API_CASE_VERSION_BINDING_INVALID
from src.apps.auto_api.models import ApiCase, ApiCaseDetailed, ApiCaseDetailedParameter, ApiCaseRelease
from src.apps.auto_api.schemas.case_schema import (
    ApiEnvironmentKeyValueItem, ApiParametrizeSuite, merge_scenario_protocol_config,
    validate_data_source_operation_list, validate_int_list, validate_model_list, validate_scenario_tag_list,
)
from src.apps.auto_api.schemas.case_version import CASE_VERSION_CONFIG_FIELDS
from src.apps.auto_api.services.api_case.mutation import ApiCaseAggregateMutationService
from src.apps.auto_api.services.api_case.parameter_validation import ApiCaseParameterValidationService
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService
from src.apps.test_center.formatters.related import format_product_module, format_project_product
from src.apps.test_center.services.project.product_module import ProductModuleService
from src.apps.user.formatters import format_user, format_user_simple
from src.common.database import ModelMutationValidationError, model_payload, save_model
from src.common.exceptions import SAVE_VALIDATION_FAILED, UPDATE_VALIDATION_FAILED


class ApiCaseMutationService:
    IDENTITY_FIELDS = {'project_product', 'module', 'name', 'case_people', 'level',
                       'scenario_layer', 'scenario_type', 'scenario_tags', 'scenario_description'}

    @classmethod
    def split_payload(cls, payload):
        return ({key: value for key, value in payload.items() if key in cls.IDENTITY_FIELDS},
                {key: value for key, value in payload.items() if key in CASE_VERSION_CONFIG_FIELDS})

    @staticmethod
    def validate_config(config, project_product_id=None):
        from src.apps.auto_api.services.callbacks.callback import ApiCallbackService
        from src.apps.auto_api.services.resource_cleanup.resource_cleanup import ApiResourceCleanupService
        validators = {
            'case_flow': lambda value: value,
            'parametrize': lambda value: validate_model_list(value, ApiParametrizeSuite, '参数化'),
            'front_custom': lambda value: validate_model_list(value, ApiEnvironmentKeyValueItem, '前置方法'),
            'front_sql': lambda value: validate_data_source_operation_list(value, '前置数据库操作', project_product_id),
            'posterior_sql': lambda value: validate_data_source_operation_list(value, '后置数据库操作', project_product_id),
            'front_headers': lambda value: ApiCaseVersionService.validate_header_ids(value, project_product_id),
            'front_public': lambda value: validate_int_list(value, '公共配置引用'),
            'front_auth_config': lambda value: validate_int_list(value, '授权配置引用'),
            'callback_checks': lambda value: ApiCallbackService.validate_config(value, project_product_id),
            'resource_cleanup': lambda value: ApiResourceCleanupService.validate_config(value, project_product_id),
        }
        return {key: validators[key](value) for key, value in config.items()}

    @staticmethod
    def _present(instance):
        data = model_payload(instance)
        data.update(project_product=format_project_product(instance.project_product),
                    module=format_product_module(instance.module), case_people=format_user(instance.case_people),
                    update_user=format_user_simple(instance.update_user), update_time=instance.update_time.isoformat())
        draft = ApiCaseVersionService.single(instance.id, 'draft', required=False)
        data['draft_version_id'] = draft.id if draft else None
        data['configuration'] = ({field: getattr(draft, field) for field in CASE_VERSION_CONFIG_FIELDS}
                                 if draft else None)
        if draft:
            data.update(data['configuration'])
        return data

    @classmethod
    @transaction.atomic
    def create(cls, payload, *, operator_id=None, record_config=True, source='internal'):
        identity, config = cls.split_payload(payload)
        if 'scenario_tags' in identity:
            identity['scenario_tags'] = validate_scenario_tag_list(identity['scenario_tags'])
        ProductModuleService.validate_crud_binding(ApiCase, identity)
        config = cls.validate_config(config, identity.get('project_product'))
        try:
            case = save_model(ApiCase, {**identity, 'update_user': operator_id})
            ApiCaseRelease.objects.create(api_case=case, **config)
        except ModelMutationValidationError as error:
            raise AutoApiError(SAVE_VALIDATION_FAILED, value=(error.errors,)) from error
        return cls._present(case)

    @classmethod
    @transaction.atomic
    def update(cls, case_id, payload, *, operator_id=None, record_config=True, source='internal'):
        case = ApiCaseVersionService.lock_case(case_id)
        ApiCaseVersionService.check_expected(case, payload.get('expected_update_time'))
        identity, config = cls.split_payload(payload)
        if 'scenario_tags' in identity:
            identity['scenario_tags'] = validate_scenario_tag_list(identity['scenario_tags'])
        ProductModuleService.validate_crud_binding(ApiCase, identity, case)
        if config:
            version = ApiCaseVersionService.editable(case_id, payload.get('release_id'))
            config = cls.validate_config(config, identity.get('project_product') or case.project_product_id)
            if config.get('callback_checks') or config.get('resource_cleanup'):
                from src.apps.auto_api.services.callbacks.callback import ApiCallbackService
                from src.apps.auto_api.services.resource_cleanup.resource_cleanup import ApiResourceCleanupService
                steps = list(version.steps.all())
                if config.get('callback_checks'):
                    ApiCallbackService.validate_execution(config['callback_checks'], steps)
                if config.get('resource_cleanup'):
                    from src.apps.auto_api.schemas.resource_cleanup import ApiResourceCleanupRules
                    rules = ApiResourceCleanupRules.model_validate({'rules': config['resource_cleanup']}).rules
                    ApiResourceCleanupService.validate_steps(rules, steps)
            for key, value in config.items():
                setattr(version, key, value)
            version.save(update_fields=list(config))
        try:
            if identity:
                case = save_model(ApiCase, identity, instance=case, partial=True)
        except ModelMutationValidationError as error:
            raise AutoApiError(UPDATE_VALIDATION_FAILED, value=(error.errors,)) from error
        ApiCaseVersionService.touch(case, operator_id)
        return cls._present(case)

    @staticmethod
    @transaction.atomic
    def delete(case_id):
        case = ApiCaseVersionService.lock_case(case_id)
        case.delete()


class ApiCaseParameterMutationService:
    DEPRECATED_FIELDS = {'data', 'json', 'file', 'protocol_type', 'body_type', 'mcp_config', 'grpc_config',
                         'protocol_expectation', 'result_data'}

    @classmethod
    def clean_payload(cls, payload, existing_body_config=None):
        cleaned = dict(payload)
        if any(field in cleaned for field in ('body_config', 'mcp_config', 'grpc_config', 'protocol_expectation')):
            cleaned['body_config'] = merge_scenario_protocol_config(cleaned.get('body_config', existing_body_config),
                cleaned.get('mcp_config'), cleaned.get('grpc_config'), cleaned.get('protocol_expectation'))
        for field in cls.DEPRECATED_FIELDS | {'expected_update_time', 'release_id', 'update_user', 'update_user_id', 'status'}:
            cleaned.pop(field, None)
        return cleaned

    @classmethod
    def create(cls, payload, *, operator_id=None, expected_update_time=None, record_config=True, source='internal'):
        step = ApiCaseDetailed.objects.select_related('release').filter(pk=payload.get('case_detailed')).first()
        if step is None:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        ApiCaseParameterValidationService.require_test_point_selection(payload)

        def create(version):
            data = ApiCaseParameterValidationService.validate(cls.clean_payload(payload))
            try:
                return model_payload(save_model(ApiCaseDetailedParameter, data))
            except ModelMutationValidationError as error:
                raise AutoApiError(SAVE_VALIDATION_FAILED, value=(error.errors,)) from error

        return ApiCaseAggregateMutationService.mutate(step.release.api_case_id, release_id=step.release_id,
            action='create_parameter', operation=create, operator_id=operator_id,
            expected_update_time=expected_update_time or payload.get('expected_update_time'))

    @classmethod
    def update(cls, parameter_id, payload, *, operator_id=None, expected_update_time=None,
               record_config=True, source='internal'):
        parameter = ApiCaseDetailedParameter.objects.select_related('case_detailed__release').filter(pk=parameter_id).first()
        if parameter is None:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        step = parameter.case_detailed
        if 'case_detailed' in payload and str(payload['case_detailed']) != str(step.id):
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)

        def update(version):
            locked = ApiCaseDetailedParameter.objects.select_for_update().get(pk=parameter_id)
            data = ApiCaseParameterValidationService.validate(cls.clean_payload(payload, locked.body_config), locked)
            try:
                return model_payload(save_model(ApiCaseDetailedParameter, data, instance=locked, partial=True))
            except ModelMutationValidationError as error:
                raise AutoApiError(UPDATE_VALIDATION_FAILED, value=(error.errors,)) from error

        return ApiCaseAggregateMutationService.mutate(step.release.api_case_id, release_id=step.release_id,
            action='update_parameter', operation=update, operator_id=operator_id,
            expected_update_time=expected_update_time or payload.get('expected_update_time'))
