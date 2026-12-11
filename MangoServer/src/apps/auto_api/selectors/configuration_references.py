from src.apps.auto_api.models import ApiCaseDetailedParameter, ApiCaseRelease
from src.common.utils.json_references import collect_json_references


class ApiConfigurationReferenceSelector:
    @staticmethod
    def public_variables(cases, ids):
        versions = ApiCaseRelease.objects.filter(api_case_id__in=cases.values('id'))
        return collect_json_references(versions, 'api_case_id', 'front_public', ids)

    @staticmethod
    def headers(cases, ids):
        versions = ApiCaseRelease.objects.filter(api_case_id__in=cases.values('id'))
        result = collect_json_references(versions, 'api_case_id', 'front_headers', ids)
        parameters = ApiCaseDetailedParameter.objects.filter(case_detailed__release__api_case_id__in=cases.values('id'))
        scenario_references = collect_json_references(parameters, 'case_detailed__release__api_case_id', 'headers', ids)
        for header_id, case_ids in scenario_references.items():
            result[header_id].update(case_ids)
        return result
