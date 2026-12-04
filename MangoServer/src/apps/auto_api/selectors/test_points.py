from django.db.models import Count, Q

from src.apps.auto_api.models import ApiCaseDetailedParameter


class ApiTestPointSelector:
    @staticmethod
    def total(cases):
        rows = cases.annotate(test_points=Count('apicasedetailed__apicasedetailedparameter', filter=Q(
            apicasedetailed__apicasedetailedparameter__is_test_point=True))).values(
                'id', 'parametrize', 'test_points').iterator(chunk_size=2000)
        return sum(max(row['test_points'], 1) * max(len(row['parametrize'] or []), 1) for row in rows)

    @staticmethod
    def ids(case_id):
        return list(ApiCaseDetailedParameter.objects.filter(
            case_detailed__case_id=case_id, is_test_point=True,
        ).values_list('id', flat=True))
