from django.db.models import Case, Count, OuterRef, Q, Subquery, Value, When

from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum as VersionStatus
from src.apps.auto_api.models import ApiCaseDetailedParameter, ApiCaseRelease


class ApiTestPointSelector:
    @staticmethod
    def total(cases):
        priority = (VersionStatus.PUBLISHED.value, VersionStatus.PREPUBLISHED.value, VersionStatus.DRAFT.value)
        selected = ApiCaseRelease.objects.filter(
            api_case_id=OuterRef('pk'), status__in=priority,
        ).annotate(priority=Case(*(When(status=status, then=Value(index)) for index, status in enumerate(priority)),
                                 default=Value(len(priority)))).order_by('priority', '-id')
        rows = cases.annotate(
            displayed_id=Subquery(selected.values('id')[:1]),
        ).values_list('displayed_id', flat=True).iterator(chunk_size=1000)
        from itertools import islice
        total = 0
        while batch := list(islice(rows, 1000)):
            versions = ApiCaseRelease.objects.filter(pk__in=[version_id for version_id in batch if version_id]).annotate(
                test_points=Count('steps__parameters', filter=Q(steps__parameters__is_test_point=True)),
            ).values_list('id', 'parametrize', 'test_points')
            counts = {version_id: max(points, 1) * max(len(groups or []), 1)
                      for version_id, groups, points in versions}
            total += sum(counts.get(version_id, 1) for version_id in batch)
        return total

    @staticmethod
    def ids(release_id):
        return list(ApiCaseDetailedParameter.objects.filter(
            case_detailed__release_id=release_id, is_test_point=True,
        ).values_list('id', flat=True))
