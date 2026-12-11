from itertools import islice
from src.apps.auto_api.formatters import api_info_configuration

from src.apps.auto_api.enums.public import ApiPublicTypeEnum
from src.apps.auto_api.enums.case import ApiCaseConfigurationFilterEnum, ApiCaseReleaseStatusEnum as VersionStatus
from src.apps.auto_api.models import ApiCase, ApiPublic
from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
from src.apps.auto_api.selectors.info_version import ApiInfoVersionSelector
from src.apps.data_factory.enums import DataFactoryCaseSourceTypeEnum
from src.apps.user.services.authorization.permission import PermissionMenuService, ProjectProductScopeService
from src.apps.test_center.selectors.publication_review import publication_configuration_summary


class ApiCaseConfigurationSelector:
    """跟随用例发布状态读取配置；不生成或修改修订。"""

    @classmethod
    def filter_queryset(cls, queryset, selections, *, user):
        selected = set(selections)
        predicates = {
            ApiCaseConfigurationFilterEnum.HAS_SQL.value: ('has_sql', True),
            ApiCaseConfigurationFilterEnum.NO_SQL.value: ('has_sql', False),
            ApiCaseConfigurationFilterEnum.HAS_DATA_FACTORY.value: ('has_data_factory', True),
            ApiCaseConfigurationFilterEnum.NO_DATA_FACTORY.value: ('has_data_factory', False),
        }
        if not selected:
            return queryset
        if any({positive.value, negative.value} <= selected for positive, negative in (
            (ApiCaseConfigurationFilterEnum.HAS_SQL, ApiCaseConfigurationFilterEnum.NO_SQL),
            (ApiCaseConfigurationFilterEnum.HAS_DATA_FACTORY, ApiCaseConfigurationFilterEnum.NO_DATA_FACTORY),
        )):
            return queryset.none()
        # 批量按展示版本读取配置，筛选后再分页。
        candidates = queryset.order_by('pk').values_list('pk', flat=True).iterator(chunk_size=200)
        matched = []
        while batch := list(islice(candidates, 200)):
            summaries = cls.collect(batch, user=user)
            matched.extend(case_id for case_id, summary in summaries.items() if all(
                summary[field] == expected for key, (field, expected) in predicates.items() if key in selected
            ))
        return queryset.filter(pk__in=matched)

    @staticmethod
    def scoped_cases(case_ids, user):
        queryset = ApiCase.objects.filter(id__in=case_ids)
        if user is None:
            return queryset.none()
        if not (PermissionMenuService.is_effective_super_admin(user)
                or ProjectProductScopeService.can_view_all_project_data(user)):
            queryset = queryset.filter(
                project_product_id__in=ProjectProductScopeService.project_product_ids_for_user(user),
            )
        return queryset
    @classmethod
    def configuration_content(cls, version, *, interface_details=False):
        factories = {}
        for factory in version.factory_configs.all():
            factories.setdefault((factory.source_type, factory.source_id), []).append({
                'id': factory.id, 'name': factory.name, 'stage': factory.stage, 'status': factory.status,
                'template_id': factory.template_id, 'sort': factory.sort,
                'cleanup_strategy': factory.cleanup_strategy, 'field_overrides': factory.field_overrides,
            })
        steps = []
        version_steps = list(version.steps.all())
        if interface_details:
            ApiInfoVersionSelector.preload_configuration(step.api_info_release for step in version_steps)
        for step in version_steps:
            scenarios = []
            for parameter in step.parameters.all():
                fields = ('name', 'front_sql', 'posterior_sql', 'ass_sql')
                if interface_details:
                    fields += ('ass_general', 'ass_jsonpath', 'ass_json_all', 'ass_text_all', 'ass_schema')
                scenarios.append({**{field: getattr(parameter, field) for field in fields},
                    'data_factory_configs': factories.get((DataFactoryCaseSourceTypeEnum.API_CASE_PARAMETER.value,
                                                           parameter.id), [])})
            item = {'api_case_detailed_parameter': scenarios}
            if interface_details:
                item['api_info_snapshot'] = {'name': step.api_info.name,
                    'configuration': api_info_configuration(step.api_info_release) if step.api_info_release else {}}
            steps.append(item)
        return {'api_case': {'front_sql': version.front_sql, 'posterior_sql': version.posterior_sql,
                             'front_public': version.front_public,
                             'data_factory_configs': factories.get((DataFactoryCaseSourceTypeEnum.API_CASE.value,
                                                                   version.api_case_id), [])},
                'api_case_detailed': steps}

    @staticmethod
    def public_sql(versions):
        ids = {public_id for version in versions for public_id in version.front_public}
        return list(ApiPublic.objects.filter(id__in=ids, type=ApiPublicTypeEnum.SQL.value).values('id', 'status'))

    @classmethod
    def collect(cls, case_ids, *, user, include_content=False, include_test_points=False):
        cases = list(cls.scoped_cases(case_ids, user).values('id', 'name'))
        selected = ApiCaseVersionSelector.displayed([case['id'] for case in cases])
        public_sql = cls.public_sql(selected.values())
        result = {}
        for case in cases:
            version = selected.get(case['id'])
            content = cls.configuration_content(version) if version else {}
            summary = cls.from_payload(case['id'], case['name'], content, public_sql=public_sql,
                                       include_content=include_content)
            summary.update(publication_status=(version.status if version and version.status != VersionStatus.DRAFT.value
                                               else 'unpublished'), release_id=version.id if version else None)
            if include_test_points:
                summary.update(ApiCaseVersionSelector.counts(version) if version else cls.test_point_counts(0, []))
            result[case['id']] = summary
        return result

    @staticmethod
    def test_point_counts(points, parametrize):
        groups = max(len(parametrize or []), 1)
        return {'test_point_scene_count': points, 'parametrize_count': groups,
                'test_point_count': max(points, 1) * groups}

    @staticmethod
    def from_payload(case_id, name, payload, *, public_sql=(), include_content=False):
        content = dict(payload or {})
        public_ids = set((content.get('api_case') or {}).get('front_public') or [])
        content['public_dependencies'] = [
            {'sql': {'global_variable_id': item['id'], 'status': item['status'],
                     'name': f"全局 SQL 引用 #{item['id']}",
                     '说明': '具体 SQL 请在有权限的全局变量详情中查看'}}
            for item in public_sql if item['id'] in public_ids
        ]
        summary = publication_configuration_summary(content, include_content=include_content)
        result = {'id': case_id, 'name': name, 'sql_count': summary['sql_count'],
                  'data_factory_count': summary['factory_count'],
                  'has_sql': summary['sql_count'] > 0, 'has_data_factory': summary['factory_count'] > 0}
        if include_content:
            result['items'] = summary['configuration_details']
        return result
