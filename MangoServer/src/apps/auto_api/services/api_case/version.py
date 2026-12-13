from copy import deepcopy
from datetime import datetime, timedelta

from django.db import models, transaction
from django.db.models import Q
from django.utils import timezone

from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum as VersionStatus
from src.apps.auto_api.enums.execution_trace import ApiCaseTraceStatus
from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.exceptions.definitions import (
    API_CASE_EDIT_CONFLICT, API_CASE_VERSION_BINDING_INVALID, API_CASE_VERSION_FROZEN,
    API_CASE_VERSION_HEADERS_INVALID, API_CASE_VERSION_NOT_VERIFIED, API_CASE_VERSION_STATE_CONFLICT,
    API_VERSION_CASE_NOT_FOUND, API_CASE_PREPUBLICATION_OWNER_REQUIRED,
    API_CASE_PREPUBLICATION_APPROVAL_FORBIDDEN,
    API_CASE_VERSION_DELETE_NOT_ALLOWED, API_CASE_LATEST_RELEASE_DELETE_NOT_ALLOWED,
    API_CASE_BATCH_APPROVAL_DUPLICATE, API_CASE_BATCH_APPROVAL_OUT_OF_SCOPE, API_CASE_BATCH_APPROVAL_REJECTED,
)
from src.apps.auto_api.models import ApiCase, ApiCaseDetailed, ApiCaseDetailedParameter, ApiCaseRelease, ApiHeaders
from src.apps.auto_api.schemas.case_version import ApiCaseVersionSelection, CASE_VERSION_CONFIG_FIELDS
from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
from src.apps.test_center.selectors.execution_result import ExecutionResultAccessSelector
from src.apps.test_center.selectors.querysets import TestCenterQuerySelector


class ApiCaseVersionService:
    @staticmethod
    def sync_publication_todos(project_product_id):
        ApiCaseVersionService.schedule_publication_todos({project_product_id})

    @staticmethod
    def schedule_publication_todos(project_product_ids):
        def reconcile():
            from src.apps.task_center.services.workbench.todo import WorkbenchTodoService
            WorkbenchTodoService.reconcile_api_case_prepublication_todos(project_product_ids=project_product_ids)

        transaction.on_commit(reconcile, robust=True)

    @staticmethod
    def lock_case(case_id):
        case = ApiCase.objects.select_for_update().filter(pk=case_id).first()
        if case is None:
            raise AutoApiError(API_VERSION_CASE_NOT_FOUND, value=(case_id,))
        return case

    @staticmethod
    def touch(case, operator_id):
        case.update_time = max(timezone.now(), case.update_time + timedelta(microseconds=1))
        case.update_user_id = operator_id
        # QuerySet.update avoids auto_now replacing the monotonic concurrency token.
        ApiCase.objects.filter(pk=case.pk).update(update_time=case.update_time, update_user_id=operator_id)

    @staticmethod
    def check_expected(case, expected_update_time):
        if isinstance(expected_update_time, str):
            try:
                expected_update_time = datetime.fromisoformat(expected_update_time.replace('Z', '+00:00'))
            except ValueError as error:
                raise AutoApiError(API_CASE_EDIT_CONFLICT) from error
        if expected_update_time is None or expected_update_time != case.update_time:
            raise AutoApiError(API_CASE_EDIT_CONFLICT)

    @staticmethod
    def single(case_id, status, *, required=True):
        versions = list(ApiCaseRelease.objects.filter(api_case_id=case_id, status=status).order_by('id')[:2])
        if len(versions) > 1 or (required and not versions):
            raise AutoApiError(API_CASE_VERSION_STATE_CONFLICT)
        return versions[0] if versions else None

    @classmethod
    def editable(cls, case_id, release_id=None):
        if cls.single(case_id, VersionStatus.PREPUBLISHED.value, required=False):
            raise AutoApiError(API_CASE_VERSION_FROZEN)
        draft = cls.single(case_id, VersionStatus.DRAFT.value)
        if release_id is not None and str(draft.id) != str(release_id):
            raise AutoApiError(API_CASE_VERSION_FROZEN)
        return draft

    @classmethod
    @transaction.atomic
    def create_draft(cls, case_id, *, operator_id, expected_update_time):
        case = cls.lock_case(case_id)
        cls.check_expected(case, expected_update_time)
        if cls.single(case_id, VersionStatus.PREPUBLISHED.value, required=False):
            raise AutoApiError(API_CASE_VERSION_FROZEN)
        draft = cls.single(case_id, VersionStatus.DRAFT.value, required=False)
        if draft:
            return draft
        current = cls.single(case_id, VersionStatus.PUBLISHED.value, required=False)
        draft = cls.copy_configuration(current, status=VersionStatus.DRAFT.value) if current else (
            ApiCaseRelease.objects.create(api_case=case))
        cls.touch(case, operator_id)
        return draft

    @classmethod
    @transaction.atomic
    def update(cls, case_id, release_id, values, *, operator_id, expected_update_time):
        case = cls.lock_case(case_id)
        cls.check_expected(case, expected_update_time)
        version = cls.editable(case_id, release_id)
        if set(values) - set(CASE_VERSION_CONFIG_FIELDS):
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        for field, value in values.items():
            setattr(version, field, deepcopy(value))
        version.full_clean()
        version.save(update_fields=list(values))
        cls.touch(case, operator_id)
        return version

    @staticmethod
    def row_values(instance, excluded):
        return {field.attname: deepcopy(getattr(instance, field.attname))
                for field in instance._meta.concrete_fields if field.name not in excluded}

    @classmethod
    @transaction.atomic
    def copy_configuration(cls, source, *, status, target_case_id=None):
        target = ApiCaseRelease.objects.create(api_case_id=target_case_id or source.api_case_id,
            parent_version=source if target_case_id is None else None,
            status=status, **{key: deepcopy(getattr(source, key)) for key in CASE_VERSION_CONFIG_FIELDS})
        step_map, parameter_map = {}, {}
        for step in source.steps.order_by('case_sort', 'id').prefetch_related('parameters'):
            new_step = ApiCaseDetailed.objects.create(release=target,
                **cls.row_values(step, {'id', 'create_time', 'release'}))
            step_map[step.id] = new_step.id
            for parameter in step.parameters.order_by('id'):
                new_parameter = ApiCaseDetailedParameter.objects.create(case_detailed=new_step,
                    **cls.row_values(parameter, {'id', 'create_time', 'update_time', 'case_detailed'}))
                parameter_map[parameter.id] = new_parameter.id
            if step.execution_config.get('empty_header_scenario_ids'):
                config = deepcopy(new_step.execution_config)
                config['empty_header_scenario_ids'] = [parameter_map[pk] for pk in config['empty_header_scenario_ids']]
                ApiCaseDetailed.objects.filter(pk=new_step.pk).update(execution_config=config)
        for field in ('callback_checks', 'resource_cleanup'):
            references = list(getattr(target, field))
            if field == 'resource_cleanup':
                for rule in getattr(target, field):
                    references.extend(rule.get('version_updates') or [])
            for rule in references:
                key = rule.get('trigger_step_key') if isinstance(rule, dict) else None
                suffix = key.removeprefix('step-') if isinstance(key, str) and key.startswith('step-') else ''
                old_id = int(suffix) if suffix.isascii() and suffix.isdecimal() else None
                if old_id not in step_map:
                    raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
                rule['trigger_step_key'] = f'step-{step_map[old_id]}'
        target.save(update_fields=['callback_checks', 'resource_cleanup'])
        cls.copy_factory_configs(source, target, parameter_map)
        return target

    @staticmethod
    def copy_factory_configs(source, target, parameter_map):
        from src.apps.data_factory.enums import DataFactoryCaseSourceTypeEnum as Source
        from src.apps.data_factory.models import DataFactoryCaseConfig
        for config in DataFactoryCaseConfig.objects.filter(api_case_release_id=source.id).order_by('id'):
            values = ApiCaseVersionService.row_values(config, {'id', 'create_time', 'update_time'})
            values['api_case_release_id'] = target.id
            if config.source_type == Source.API_CASE_PARAMETER.value:
                if config.source_id not in parameter_map:
                    raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
                values['source_id'] = parameter_map[config.source_id]
            elif config.source_type == Source.API_CASE.value:
                values['source_id'] = target.api_case_id
            DataFactoryCaseConfig.objects.create(**values)

    @staticmethod
    def validate_header_ids(value, project_product_id):
        if not isinstance(value, list) or any(type(header_id) is not int or header_id <= 0 for header_id in value):
            raise AutoApiError(API_CASE_VERSION_HEADERS_INVALID)
        ids = set(value)
        found = set(ApiHeaders.objects.filter(pk__in=ids, project_product_id=project_product_id).values_list('id', flat=True))
        if ids != found:
            raise AutoApiError(API_CASE_VERSION_HEADERS_INVALID)
        return deepcopy(value)

    @classmethod
    def freeze_dependencies(cls, version):
        from src.apps.auto_api.services.api_info.version import ApiInfoVersionService
        cls.validate_header_ids(version.front_headers, version.api_case.project_product_id)
        steps = list(version.steps.select_related('api_info_release', 'api_info').prefetch_related('parameters'))
        if not steps:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        for step in steps:
            revision = step.api_info_release or ApiInfoVersionService.resolve_current_published(step.api_info_id)
            if revision.api_info_id != step.api_info_id:
                raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
            ApiInfoVersionService.verify_version(revision, executable=True)
            step.api_info_release = revision
            step.save(update_fields=['api_info_release'])
            parameters = list(step.parameters.all())
            if not parameters:
                raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
            for parameter in parameters:
                cls.validate_header_ids(parameter.headers, version.api_case.project_product_id)

    @classmethod
    @transaction.atomic
    def freeze(cls, case_id, *, operator_id=None):
        cls.lock_case(case_id)
        draft = cls.single(case_id, VersionStatus.DRAFT.value)
        version = cls.copy_configuration(draft, status=VersionStatus.FROZEN.value)
        cls.freeze_dependencies(version)
        return version

    @staticmethod
    def selection(version, source):
        return ApiCaseVersionSelection(case_id=version.api_case_id, release_id=version.id,
                                       version_no=version.version_no, execution_source=source)

    @classmethod
    def resolve_release(cls, case_id, release_id, *, source=None):
        version = ApiCaseVersionSelector.versions().filter(pk=release_id, api_case_id=case_id).first()
        allowed = {'published': {VersionStatus.PUBLISHED.value, VersionStatus.DEPRECATED.value},
                   'prepublished': {VersionStatus.PREPUBLISHED.value},
                   'editing': {VersionStatus.FROZEN.value}}
        if source is None and version is not None:
            source = next((mode for mode, statuses in allowed.items() if version.status in statuses), None)
        if version is None or version.status not in allowed.get(source, set()):
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        return cls.selection(version, source)

    @classmethod
    def resolve_current_published(cls, case_id):
        return cls.selection(cls.single(case_id, VersionStatus.PUBLISHED.value), 'published')

    @classmethod
    def verify_product_owner(cls, case_id, operator_id):
        case = ApiCase.objects.get(pk=case_id)
        if not TestCenterQuerySelector.has_project_product_owner(case.project_product_id):
            raise AutoApiError(API_CASE_PREPUBLICATION_OWNER_REQUIRED)
        if not TestCenterQuerySelector.is_project_product_owner(case.project_product_id, operator_id):
            raise AutoApiError(API_CASE_PREPUBLICATION_APPROVAL_FORBIDDEN)

    @classmethod
    def comparable(cls, version):
        loaded = ApiCaseVersionSelector.versions().get(pk=version.id)
        return ApiCaseVersionSelector.comparison(loaded)

    @staticmethod
    def latest_validation_trace(case_id, release_id):
        return ApiCaseVersionSelector.latest_validation_trace(case_id, release_id)

    @classmethod
    @transaction.atomic
    def submit_prepublication(cls, case_id, release_id, *, operator_id, expected_update_time):
        case = cls.lock_case(case_id)
        cls.check_expected(case, expected_update_time)
        draft = cls.editable(case_id)
        candidate = ApiCaseRelease.objects.filter(pk=release_id, api_case_id=case_id,
                                                  status=VersionStatus.FROZEN.value).first()
        if candidate is None:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        latest = cls.latest_validation_trace(case_id, candidate.id)
        if (latest is None or latest.status != ApiCaseTraceStatus.SUCCESS
                or cls.comparable(draft) != cls.comparable(candidate)):
            raise AutoApiError(API_CASE_VERSION_NOT_VERIFIED)
        if not TestCenterQuerySelector.has_project_product_owner(case.project_product_id):
            raise AutoApiError(API_CASE_PREPUBLICATION_OWNER_REQUIRED)
        candidate.status = VersionStatus.PREPUBLISHED.value
        candidate.save(update_fields=['status'])
        source_params = list(ApiCaseDetailedParameter.objects.filter(case_detailed__release=draft).order_by(
            'case_detailed__case_sort', 'case_detailed_id', 'id').values_list('is_test_point', flat=True))
        target_params = list(ApiCaseDetailedParameter.objects.filter(case_detailed__release=candidate).order_by(
            'case_detailed__case_sort', 'case_detailed_id', 'id'))
        for parameter, enabled in zip(target_params, source_params, strict=True):
            if parameter.is_test_point != enabled:
                parameter.is_test_point = enabled
                parameter.save(update_fields=['is_test_point', 'update_time'])
        cls.touch(case, operator_id)
        cls.sync_publication_todos(case.project_product_id)
        return candidate

    @classmethod
    @transaction.atomic
    def approve_prepublication(cls, case_id, *, operator_id):
        case = cls.lock_case(case_id)
        cls.verify_product_owner(case_id, operator_id)
        candidate = cls.single(case_id, VersionStatus.PREPUBLISHED.value)
        evidence = cls.latest_validation_trace(case_id, candidate.id)
        if evidence is None or evidence.status != ApiCaseTraceStatus.SUCCESS:
            raise AutoApiError(API_CASE_VERSION_NOT_VERIFIED)
        maximum = ApiCaseRelease.objects.filter(api_case_id=case_id).aggregate(n=models.Max('version_no'))['n'] or 0
        ApiCaseRelease.objects.filter(api_case_id=case_id, status=VersionStatus.PUBLISHED.value).update(
            status=VersionStatus.DEPRECATED.value)
        candidate.version_no = maximum + 1
        candidate.status = VersionStatus.PUBLISHED.value
        candidate.published_by_id = operator_id
        candidate.published_at = timezone.now()
        candidate.save(update_fields=['version_no', 'status', 'published_by', 'published_at'])
        cls.touch(case, operator_id)
        cls.sync_publication_todos(case.project_product_id)
        return candidate

    @classmethod
    @transaction.atomic
    def approve_prepublication_batch(cls, items, *, operator_id, allowed_products):
        requested = {}
        for item in items:
            case_id = item['case_id']
            if case_id in requested:
                raise AutoApiError(API_CASE_BATCH_APPROVAL_DUPLICATE, value=(case_id,))
            requested[case_id] = item
        cases = {case.id: case for case in ApiCase.objects.select_for_update().filter(
            pk__in=requested,
        ).only('id', 'project_product_id', 'update_time').order_by('id')}
        product_ids = {case.project_product_id for case in cases.values()}
        if allowed_products is not None and (len(cases) != len(requested) or product_ids - allowed_products):
            raise AutoApiError(API_CASE_BATCH_APPROVAL_OUT_OF_SCOPE)

        configured_products = TestCenterQuerySelector.project_product_ids_with_owners(product_ids)
        owned_products = TestCenterQuerySelector.owned_project_product_ids(operator_id)
        candidates_by_case = {}
        for candidate in ApiCaseRelease.objects.filter(
            api_case_id__in=requested, status=VersionStatus.PREPUBLISHED.value,
        ).only('api_case_id', 'status').order_by('id'):
            candidates_by_case.setdefault(candidate.api_case_id, []).append(candidate)
        candidate_ids = {case_id: item['release_id'] for case_id, item in requested.items()}
        validation_statuses = ApiCaseVersionSelector.latest_validation_statuses(candidate_ids)
        for case_id, item in requested.items():
            case = cases.get(case_id)
            candidates = candidates_by_case.get(case_id, ())
            try:
                if case is None:
                    raise AutoApiError(API_VERSION_CASE_NOT_FOUND, value=(case_id,))
                cls.check_expected(case, item['expected_update_time'])
                if case.project_product_id not in configured_products:
                    raise AutoApiError(API_CASE_PREPUBLICATION_OWNER_REQUIRED)
                if case.project_product_id not in owned_products:
                    raise AutoApiError(API_CASE_PREPUBLICATION_APPROVAL_FORBIDDEN)
                if len(candidates) != 1 or candidates[0].id != item['release_id']:
                    raise AutoApiError(API_CASE_VERSION_STATE_CONFLICT)
                if validation_statuses.get(case_id) != ApiCaseTraceStatus.SUCCESS:
                    raise AutoApiError(API_CASE_VERSION_NOT_VERIFIED)
            except AutoApiError as error:
                raise AutoApiError(API_CASE_BATCH_APPROVAL_REJECTED, value=(case_id, error.msg),
                                   details={'case_id': case_id, 'reason_code': error.code}) from error

        releases = ApiCaseRelease.objects.filter(api_case_id__in=requested)
        maximums = dict(releases.order_by().values('api_case_id').annotate(
            maximum=models.Max('version_no'),
        ).values_list('api_case_id', 'maximum'))
        releases.filter(status=VersionStatus.PUBLISHED.value).update(status=VersionStatus.DEPRECATED.value)
        now = timezone.now()
        published = [candidates_by_case[case_id][0] for case_id in requested]
        for candidate in published:
            candidate.version_no = (maximums[candidate.api_case_id] or 0) + 1
            candidate.status = VersionStatus.PUBLISHED.value
            candidate.published_by_id = operator_id
            candidate.published_at = now
        ApiCaseRelease.objects.bulk_update(published, ['version_no', 'status', 'published_by', 'published_at'])
        for case in cases.values():
            case.update_time = max(now, case.update_time + timedelta(microseconds=1))
            case.update_user_id = operator_id
        ApiCase.objects.bulk_update(cases.values(), ['update_time', 'update_user'])
        cls.schedule_publication_todos(product_ids)
        return published

    @classmethod
    @transaction.atomic
    def revert_prepublication(cls, case_id, *, operator_id):
        case = cls.lock_case(case_id)
        candidate = cls.single(case_id, VersionStatus.PREPUBLISHED.value)
        candidate.status = VersionStatus.FROZEN.value
        candidate.save(update_fields=['status'])
        cls.touch(case, operator_id)
        cls.sync_publication_todos(case.project_product_id)
        return candidate

    @classmethod
    @transaction.atomic
    def unpublish(cls, case_id, release_id, *, operator_id):
        case = cls.lock_case(case_id)
        cls.verify_product_owner(case_id, operator_id)
        version = cls.single(case_id, VersionStatus.PUBLISHED.value)
        if version.id != release_id:
            raise AutoApiError(API_CASE_VERSION_STATE_CONFLICT)
        version.status = VersionStatus.RETIRED.value
        version.save(update_fields=['status'])
        from src.apps.test_center.services.reporting.test_suite.unstarted_detail import UnstartedDetailService
        UnstartedDetailService.prune_case_locked(case_id)
        cls.touch(case, operator_id)
        return version

    @classmethod
    def check_checkout_unlocked(cls, case_id):
        if cls.single(case_id, VersionStatus.PREPUBLISHED.value, required=False):
            raise AutoApiError(API_CASE_VERSION_FROZEN)

    @classmethod
    @transaction.atomic
    def checkout_to_editing(cls, case_id, release_id, *, operator_id, expected_update_time):
        case = cls.lock_case(case_id)
        cls.check_expected(case, expected_update_time)
        cls.check_checkout_unlocked(case_id)
        source = ApiCaseRelease.objects.filter(pk=release_id, api_case_id=case_id).first()
        if source is None or source.status == VersionStatus.DRAFT.value:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        previous = cls.single(case_id, VersionStatus.DRAFT.value, required=False)
        if previous:
            previous.delete()
        draft = cls.copy_configuration(source, status=VersionStatus.DRAFT.value)
        cls.touch(case, operator_id)
        return draft

    @classmethod
    @transaction.atomic
    def delete_version(cls, case_id, release_id, *, operator_id, expected_update_time):
        from django.db.models.deletion import ProtectedError
        from src.apps.auto_api.models import ApiCaseExecutionTrace
        case = cls.lock_case(case_id)
        cls.check_expected(case, expected_update_time)
        versions = ApiCaseRelease.objects.filter(api_case_id=case_id)
        version = versions.filter(pk=release_id).first()
        if version is None or version.status not in {
            VersionStatus.FROZEN.value, VersionStatus.DEPRECATED.value, VersionStatus.RETIRED.value,
        }:
            raise AutoApiError(API_CASE_VERSION_DELETE_NOT_ALLOWED)
        if ApiCaseExecutionTrace.objects.filter(
                case_id=case_id).filter(
            Q(summary__case_release_id__in=(version.id, str(version.id))) |
            Q(summary__legacy_api_version__release_id__in=(version.id, str(version.id)))
        ).exists() or ExecutionResultAccessSelector.has_api_case_version_evidence(case_id, release_id):
            raise AutoApiError(API_CASE_VERSION_STATE_CONFLICT)
        if version.version_no is not None and not versions.filter(version_no__gt=version.version_no).exists():
            raise AutoApiError(API_CASE_LATEST_RELEASE_DELETE_NOT_ALLOWED)
        if version.version_no is not None and (
            version.derived_versions.exists() or version.module_coverage_cases.exists() or
            version.module_coverage_snapshots.exists()
        ):
            raise AutoApiError(API_CASE_VERSION_STATE_CONFLICT)
        try:
            version.delete()
        except ProtectedError as error:
            raise AutoApiError(API_CASE_VERSION_STATE_CONFLICT) from error
        cls.touch(case, operator_id)
        return {'case_id': case_id, 'release_id': release_id}

    @classmethod
    @transaction.atomic
    def set_test_point(cls, case_id, release_id, parameter_id, enabled, *, operator_id, expected_update_time):
        from src.apps.auto_api.services.api_case.parameter_validation import ApiCaseParameterValidationService
        ApiCaseParameterValidationService.require_test_point_selection({'is_test_point': enabled})
        case = cls.lock_case(case_id)
        cls.check_expected(case, expected_update_time)
        parameter = ApiCaseDetailedParameter.objects.filter(pk=parameter_id,
            case_detailed__release_id=release_id, case_detailed__release__api_case_id=case_id).first()
        if parameter is None:
            raise AutoApiError(API_CASE_VERSION_BINDING_INVALID)
        previous = parameter.is_test_point
        if previous == enabled:
            return parameter
        parameter.is_test_point = enabled
        parameter.save(update_fields=['is_test_point', 'update_time'])
        cls.touch(case, operator_id)
        from src.common.logging import log
        transaction.on_commit(lambda: log.api.info(
            f'API 测试点修正 case_id={case_id} release_id={release_id} scenario_id={parameter_id} '
            f'operator_id={operator_id} before={previous} after={enabled}'), robust=True)
        return parameter

    @classmethod
    def normalize_batch_execution_version(cls, execution_version):
        if execution_version not in ('editing', 'prepublished', 'published'):
            raise AutoApiError(API_CASE_VERSION_STATE_CONFLICT)
        return execution_version

    @classmethod
    @transaction.atomic
    def resolve_batch_executions(cls, case_ids, *, execution_version, operator_id=None):
        mode = cls.normalize_batch_execution_version(execution_version)
        result = {}
        for case_id in sorted(set(case_ids)):
            cls.lock_case(case_id)
            version = cls.freeze(case_id, operator_id=operator_id) if mode == 'editing' else cls.single(case_id, mode)
            result[case_id] = cls.selection(version, mode)
        return result

    @classmethod
    def inspect_api_info_delete_dependencies(cls, api_info_id):
        references = list(ApiCaseDetailed.objects.filter(api_info_id=api_info_id).values(
            'id', 'release_id', 'release__api_case_id', 'release__status'))
        return {'can_delete': not references, 'blockers': [f'用例版本 {row["release_id"]}' for row in references[:10]],
                'references': references}

    @classmethod
    def find_api_info_history_references(cls, api_info_id, *, api_info_release_id=None):
        query = ApiCaseDetailed.objects.filter(api_info_id=api_info_id).exclude(release__status=VersionStatus.DRAFT.value)
        if api_info_release_id is not None:
            query = query.filter(api_info_release_id=api_info_release_id)
        return list(query.values('id', 'release_id', 'release__api_case_id', 'api_info_release_id'))
