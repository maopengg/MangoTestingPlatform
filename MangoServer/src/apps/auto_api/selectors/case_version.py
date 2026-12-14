from copy import deepcopy
from itertools import islice

from django.db.models import BigIntegerField, CharField, Exists, F, OuterRef, Prefetch, Q, Subquery, Window
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast, Coalesce, RowNumber

from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum as VersionStatus
from src.apps.auto_api.enums.execution_trace import ApiCaseTraceSourceType, ApiCaseTraceStatus
from src.apps.auto_api.models import (
    ApiCaseDetailed, ApiCaseDetailedParameter, ApiCaseExecutionTrace, ApiCaseRelease, ApiInfoRelease,
)
from src.apps.auto_api.schemas.case_version import CASE_VERSION_CONFIG_FIELDS
from src.apps.auto_api.formatters import api_info_configuration
from src.apps.auto_api.enums.info import ApiInfoVersionStatusEnum as InfoStatus
from src.apps.auto_api.selectors.info_version import ApiInfoVersionSelector
from src.apps.test_center.enums.case import CasePublicationStatusEnum


class ApiCaseVersionSelector:
    @staticmethod
    def history_release_labels(release_ids):
        labels = VersionStatus.obj()
        return {
            (case_id, release_id): (
                f'{labels[status]} V{number}' if number else
                f'{labels[status]} #{release_id}' if status != VersionStatus.DRAFT.value else labels[status]
            )
            for case_id, release_id, status, number in ApiCaseRelease.objects.filter(pk__in=release_ids)
            .values_list('api_case_id', 'id', 'status', 'version_no')
            if status in labels
        }

    @staticmethod
    def latest_step_debug_trace(step, *, test_env, user_id):
        return ApiCaseExecutionTrace.objects.filter(
            case_id=step.release.api_case_id,
            source_type__in=(ApiCaseTraceSourceType.DEBUG_CASE, ApiCaseTraceSourceType.MCP),
            test_env=test_env,
            user_id=user_id,
            summary__partial_execution__in=(True, 'True', 'true'),
            summary__case_release_id__in=(step.release_id, str(step.release_id)),
            summary__case_detailed_id__in=(step.id, str(step.id)),
        ).order_by('-create_time', '-id').first()

    @staticmethod
    def validation_traces():
        return ApiCaseExecutionTrace.objects.filter(finished_at__isnull=False).exclude(
            source_type=ApiCaseTraceSourceType.DEBUG_CASE,
        ).filter(
            Q(summary__partial_execution__isnull=True) | ~Q(summary__partial_execution__in=(True, 'True', 'true')),
        )

    @classmethod
    def latest_validation_trace(cls, case_id, release_id):
        return cls.validation_traces().filter(
            case_id=case_id, summary__case_release_id__in=(release_id, str(release_id)),
        ).order_by('-started_at', '-id').first()

    @classmethod
    def latest_validation_statuses(cls, releases):
        if not releases:
            return {}
        pairs = [Q(case_id=case_id, summary__case_release_id__in=(release_id, str(release_id)))
                 for case_id, release_id in releases.items()]
        return dict(cls.validation_traces().filter(Q(*pairs, _connector=Q.OR)).order_by().annotate(
            validation_rank=Window(RowNumber(), partition_by=[F('case_id')],
                                   order_by=[F('started_at').desc(), F('id').desc()]),
        ).filter(validation_rank=1).values_list('case_id', 'status'))

    @staticmethod
    def frozen_ids(case_id):
        return ApiCaseRelease.objects.filter(api_case_id=case_id, status=VersionStatus.FROZEN.value).values('id')

    @classmethod
    def latest_matching_editing_result(cls, case_id, results):
        draft = cls.versions().filter(api_case_id=case_id, status=VersionStatus.DRAFT.value).first()
        if draft is None:
            return None
        finished_states = (ApiCaseTraceStatus.FAIL, ApiCaseTraceStatus.SUCCESS,
                           ApiCaseTraceStatus.CLEANUP_FAIL, ApiCaseTraceStatus.SKIP)
        editing_traces = cls.validation_traces().filter(
            case_id=case_id, trace_id=OuterRef('trace_id'), summary__execution_source='editing',
            status__in=finished_states,
        ).annotate(
            version_key=Cast(KeyTextTransform('case_release_id', 'summary'), CharField()),
        ).filter(version_key=OuterRef('release_key'))
        latest_by_release = results.filter(
            release_id__isnull=False, status__in=finished_states,
        ).annotate(
            release_key=Cast('release_id', CharField()),
            release_result_rank=Window(
                RowNumber(), partition_by=F('release_id'), order_by=[F('create_time').desc(), F('id').desc()],
            ),
        ).filter(Exists(editing_traces), release_result_rank=1).order_by('-create_time', '-id')

        draft_config = cls.comparison(draft, normalize_scenario_references=True)
        candidates = latest_by_release.values_list('id', 'release_id').iterator(chunk_size=8)
        while batch := list(islice(candidates, 8)):
            versions = cls.versions().filter(api_case_id=case_id).exclude(status=VersionStatus.DRAFT.value).in_bulk(
                {release_id for _, release_id in batch},
            )
            for result_id, release_id in batch:
                version = versions.get(release_id)
                if version is None or cls.comparison(version, normalize_scenario_references=True) != draft_config:
                    continue
                if not ApiCaseRelease.objects.filter(
                    pk=draft.id, status=VersionStatus.DRAFT.value, api_case__update_time=draft.api_case.update_time,
                ).exists():
                    return None
                step_ids, parameter_ids = {}, {}
                for source, target in zip(version.steps.all(), draft.steps.all(), strict=True):
                    step_ids[str(source.id)] = str(target.id)
                    for original, current in zip(source.parameters.all(), target.parameters.all(), strict=True):
                        parameter_ids[str(original.id)] = str(current.id)
                return result_id, {'step_ids': step_ids, 'parameter_ids': parameter_ids}
        return None

    @staticmethod
    def identity(version_id):
        row = ApiCaseRelease.objects.values(
            'id', 'api_case_id', 'status', 'version_no', 'api_case__update_time',
        ).get(pk=version_id)
        return {'release_id': row['id'], 'case_id': row['api_case_id'], 'status': row['status'],
                'version_no': row['version_no'],
                'expected_update_time': row['api_case__update_time'].isoformat()}

    @staticmethod
    def row(instance):
        return {field.name: getattr(instance, field.attname)
                for field in instance._meta.concrete_fields}

    @classmethod
    def configuration(cls, version):
        steps = list(version.steps.all())
        ApiInfoVersionSelector.preload_configuration(step.api_info_release for step in steps)
        return {'release_id': version.id, 'case_id': version.api_case_id,
                'configuration': {field: getattr(version, field) for field in CASE_VERSION_CONFIG_FIELDS},
                'steps': [{**cls.row(step), 'api_info_name': step.api_info.name,
                           'api_info_configuration': (api_info_configuration(step.api_info_release)
                                                      if step.api_info_release else {}),
                           'api_info_release_id': step.api_info_release_id,
                           'parameters': [cls.row(parameter) for parameter in step.parameters.all()]}
                          for step in steps],
                'factory_configs': [{**cls.row(config), 'template': {
                    'id': config.template_id, 'name': config.template.name,
                }} for config in version.factory_configs.all()]}

    @classmethod
    def present(cls, version):
        return {key: value for key, value in cls.row(version).items() if key not in CASE_VERSION_CONFIG_FIELDS} | {
                'name': version.api_case.name, 'expected_update_time': version.api_case.update_time.isoformat(),
                'published_by_name': version.published_by.name if version.published_by else None,
                'version_label': f'V{version.version_no}' if version.version_no else version.status,
                **cls.counts(version)}

    @staticmethod
    def versions():
        from src.apps.data_factory.models import DataFactoryCaseConfig
        parameters = ApiCaseDetailedParameter.objects.order_by('id')
        current = ApiInfoRelease.objects.filter(api_info_id=OuterRef('api_info_id'),
            status=InfoStatus.PUBLISHED.value).order_by('-version_no')
        steps = ApiCaseDetailed.objects.annotate(effective_revision_id=Coalesce('api_info_release_id',
            Subquery(current.values('id')[:1]), output_field=BigIntegerField())).select_related(
                'api_info', 'api_info_release').order_by(
            'case_sort', 'id').prefetch_related(Prefetch('parameters', queryset=parameters))
        return ApiCaseRelease.objects.select_related('api_case', 'published_by').prefetch_related(
            Prefetch('steps', queryset=steps),
            Prefetch('factory_configs', queryset=DataFactoryCaseConfig.objects.select_related('template')))

    @classmethod
    def displayed(cls, case_ids):
        candidates = cls.versions().filter(api_case_id__in=case_ids, status__in=[
            VersionStatus.DRAFT.value, VersionStatus.PREPUBLISHED.value, VersionStatus.PUBLISHED.value,
        ]).order_by('api_case_id', '-id')
        priority = {VersionStatus.PREPUBLISHED.value: 0, VersionStatus.PUBLISHED.value: 1,
                    VersionStatus.DRAFT.value: 2}
        selected = {}
        for version in candidates:
            previous = selected.get(version.api_case_id)
            if previous is None or priority[version.status] < priority[previous.status]:
                selected[version.api_case_id] = version
        return selected

    @staticmethod
    def point_ids(version):
        return [parameter.id for step in version.steps.all() for parameter in step.parameters.all()
                if parameter.is_test_point is True]

    @classmethod
    def counts(cls, version):
        points = len(cls.point_ids(version))
        groups = max(len(version.parametrize), 1)
        return {'test_point_scene_count': points, 'parametrize_count': groups,
                'test_point_count': max(points, 1) * groups}

    @classmethod
    def comparison(cls, version, *, normalize_scenario_references=False):
        steps = list(version.steps.all())
        positions = {f'step-{step.id}': index for index, step in enumerate(steps)}
        configuration = {field: deepcopy(getattr(version, field))
                         for field in CASE_VERSION_CONFIG_FIELDS if field != 'case_flow'}
        for field in ('callback_checks', 'resource_cleanup'):
            references = list(configuration[field])
            if field == 'resource_cleanup':
                for rule in configuration[field]:
                    references.extend(rule.get('version_updates') or [])
            for rule in references:
                rule['trigger_step_key'] = positions.get(rule.get('trigger_step_key'), rule.get('trigger_step_key'))
        parameters = {}
        children = []
        for index, step in enumerate(steps):
            scenes = list(step.parameters.all())
            parameters.update({parameter.id: (index, position) for position, parameter in enumerate(scenes)})
            children.append({'api_info_id': step.api_info_id,
                'api_info_release_id': getattr(step, 'effective_revision_id', step.api_info_release_id),
                'case_sort': step.case_sort, 'execution_config': deepcopy(step.execution_config),
                'parameters': [{field.attname: deepcopy(getattr(parameter, field.attname))
                    for field in parameter._meta.concrete_fields
                    if field.name not in {'id', 'create_time', 'update_time', 'case_detailed', 'is_test_point'}}
                    for parameter in scenes]})
        if normalize_scenario_references:
            for child in children:
                ids = child['execution_config'].get('empty_header_scenario_ids')
                if ids:
                    child['execution_config']['empty_header_scenario_ids'] = [
                        parameters.get(pk, pk) for pk in ids
                    ]
        from src.apps.data_factory.enums import DataFactoryCaseSourceTypeEnum as FactorySource
        factories = []
        for config in version.factory_configs.all():
            values = {field.attname: deepcopy(getattr(config, field.attname)) for field in config._meta.concrete_fields
                      if field.name not in {'id', 'create_time', 'update_time', 'update_user', 'api_case_release'}}
            if config.source_type == FactorySource.API_CASE_PARAMETER.value:
                values['source_id'] = parameters.get(config.source_id)
            factories.append(values)
        return {'configuration': configuration, 'steps': children,
                'factories': sorted(factories, key=lambda item: (item['source_type'], str(item['source_id']), item['sort']))}

    @classmethod
    def publication_states(cls, case_ids):
        grouped = {}
        for version in cls.versions().filter(api_case_id__in=case_ids, status__in=[
            VersionStatus.DRAFT.value, VersionStatus.PREPUBLISHED.value, VersionStatus.PUBLISHED.value]):
            grouped.setdefault(version.api_case_id, {})[version.status] = version
        result = {}
        for case_id in case_ids:
            versions = grouped.get(case_id, {})
            draft = versions.get(VersionStatus.DRAFT.value)
            candidate = versions.get(VersionStatus.PREPUBLISHED.value)
            published = versions.get(VersionStatus.PUBLISHED.value)
            status = (CasePublicationStatusEnum.PREPUBLISHED if candidate else
                      CasePublicationStatusEnum.PUBLISHED if published else CasePublicationStatusEnum.UNPUBLISHED)
            result[case_id] = {'draft_version_id': draft.id if draft else None,
                'prepublished_release_id': candidate.id if candidate else None,
                'published_release_id': published.id if published else None,
                'published_version_label': f'V{published.version_no}' if published else None,
                'publication_status': status.value,
                'has_unpublished_changes': bool(draft and published and cls.comparison(draft) != cls.comparison(published))}
        return result
