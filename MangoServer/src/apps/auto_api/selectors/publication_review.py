from urllib.parse import urlsplit

from mangotools.enums import MethodEnum

from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum
from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.exceptions.definitions import API_VERSION_CASE_NOT_FOUND, API_CASE_PREPUBLICATION_NOT_FOUND
from src.apps.auto_api.models import ApiCase
from src.apps.auto_api.enums.public import ApiPublicTypeEnum
from src.apps.auto_api.selectors.querysets import ApiQuerySelector
from src.apps.auto_api.selectors.case_configuration import ApiCaseConfigurationSelector
from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
from src.apps.auto_api.selectors.case_list_execution import ApiCaseListExecutionSelector
from src.apps.test_center.enums import TestCaseTypeEnum
from src.apps.test_center.selectors.publication_review import publication_review_eligibility, publication_review_summary
from src.apps.test_center.selectors.querysets import TestCenterQuerySelector
from src.apps.test_center.services.project.product_module import ProductModuleService


class ApiPublicationReviewSelector:
    @classmethod
    def review_batch(cls, case_ids, *, user):
        case_ids = list(dict.fromkeys(case_ids))
        scoped_cases = ApiCaseConfigurationSelector.scoped_cases(case_ids, user)
        cases = {case.id: case for case in ProductModuleService.with_full_paths(
            scoped_cases.select_related('project_product', 'case_people'), 'module',
        )}
        releases = {}
        for release in ApiCaseVersionSelector.versions().filter(
            api_case_id__in=cases, status=ApiCaseReleaseStatusEnum.PREPUBLISHED.value,
        ).order_by('-id'):
            releases.setdefault(release.api_case_id, release)
        if not releases:
            return []
        statuses = ApiCaseListExecutionSelector.completed_statuses_for_releases(releases)
        owned_products = TestCenterQuerySelector.owned_project_product_ids(user.id)
        public_sql = ApiCaseConfigurationSelector.public_sql(releases.values())
        return [
            cls.review_row(cases[case_id], releases[case_id], statuses.get(case_id), owned_products, public_sql)
            for case_id in case_ids if case_id in releases
        ]

    @staticmethod
    def review_row(case, release, execution_status, owned_products, public_sql):
        config = ApiCaseConfigurationSelector.from_payload(
            case.id, case.name, ApiCaseConfigurationSelector.configuration_content(release),
            public_sql=public_sql, include_content=True,
        )
        return {
            'id': case.id, 'name': case.name,
            'owner': case.case_people.name if case.case_people else '未设置',
            'product': case.project_product.name, 'module': case.module.get_full_path() if case.module else '未设置',
            'status': execution_status, 'publication_status': release.status, 'scenario_tags': case.scenario_tags or [],
            'release_id': release.id, 'expected_update_time': case.update_time.isoformat(),
            'sql_count': config['sql_count'], 'factory_count': config['data_factory_count'],
            'configuration_details': config['items'],
            'eligibility_reasons': publication_review_eligibility(
                is_pending=True, execution_status=execution_status, is_owner=case.project_product_id in owned_products,
            ),
        }

    @staticmethod
    def content(payload):
        content = dict(payload or {})
        steps, methods, details = [], [], []
        for index, step in enumerate(content.get('api_case_detailed') or [], 1):
            snapshot = step.get('api_info_snapshot') or {}
            info = (snapshot.get('payload') or {}).get('api_info') or {}
            method = MethodEnum.obj().get(info.get('method'), '未知协议／方法')
            methods.append(method)
            steps.append(f"{index}. {snapshot.get('name') or '未命名接口'} · {method} {urlsplit(str(info.get('url') or '')).path}")
            scenarios = step.get('api_case_detailed_parameter') or []
            details.append({'title': steps[-1], 'lines': [
                f"场景 {position}：{scenario.get('name') or '未命名'}；断言配置 " + '、'.join(
                    label for key, label in (
                        ('ass_general', '通用'), ('ass_jsonpath', 'JSONPath'), ('ass_sql', 'SQL'),
                        ('ass_json_all', 'JSON 全匹配'), ('ass_text_all', '文本全匹配'), ('ass_schema', 'Schema'),
                    ) if scenario.get(key)
                ) for position, scenario in enumerate(scenarios, 1)
            ] or ['未配置参数场景']})
        content.update(steps=steps, methods=methods, step_details=details)
        public_ids = (content.get('api_case') or {}).get('front_public') or []
        if public_ids:
            content['public_dependencies'] = [{'id': item['id'], 'status': item['status'], 'sql': item['value'], 'name': item['name']} for item in ApiQuerySelector.api_public().filter(
                id__in=public_ids, type=ApiPublicTypeEnum.SQL.value).values('id', 'status', 'name', 'value')]
        return content

    @classmethod
    def review(cls, case_id, operator_id):
        case = ApiCase.objects.select_related('project_product', 'module', 'case_people').filter(id=case_id).first()
        if not case:
            raise AutoApiError(API_VERSION_CASE_NOT_FOUND, value=(case_id,))
        release = ApiCaseVersionSelector.versions().filter(
            api_case_id=case_id, status=ApiCaseReleaseStatusEnum.PREPUBLISHED.value).first()
        if not release:
            raise AutoApiError(API_CASE_PREPUBLICATION_NOT_FOUND)
        config = ApiCaseConfigurationSelector.configuration_content(release, interface_details=True)
        content = cls.content(config)
        latest = ApiCaseListExecutionSelector.collect(
            [case_id], version=release.status, release_id=release.id,
        )[case_id]
        result = publication_review_summary(case, product=case.project_product,
                                          case_type=TestCaseTypeEnum.API.value, status=release.status,
                                          is_pending=True,
                                          content=content, operator_id=operator_id, release_id=release.id,
                                          execution_status=latest['status'])
        configuration = ApiCaseConfigurationSelector.from_payload(
            case.id, case.name, config, public_sql=ApiCaseConfigurationSelector.public_sql([release]),
            include_content=True,
        )
        result.update(sql_count=configuration['sql_count'], factory_count=configuration['data_factory_count'],
                      configuration_details=configuration['items'], release_id=release.id,
                      expected_update_time=case.update_time.isoformat())
        return result
