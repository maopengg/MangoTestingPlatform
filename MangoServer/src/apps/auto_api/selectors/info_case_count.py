from django.db.models import Count, Exists, IntegerField, OuterRef, Subquery, Value
from django.db.models.functions import Coalesce

from src.apps.auto_api.models import ApiCaseDetailed
from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum as VersionStatus


class ApiInfoCaseCountSelector:
    """与绑定 Case 明细入口一致：当前步骤绑定按 Case 去重，不扫描历史快照。"""

    ACTIVE_VERSION_STATES = (VersionStatus.DRAFT.value, VersionStatus.PREPUBLISHED.value, VersionStatus.PUBLISHED.value)

    @classmethod
    def count_expression(cls):
        bindings = ApiCaseDetailed.objects.filter(api_info_id=OuterRef('pk'),
            release__status__in=cls.ACTIVE_VERSION_STATES).order_by().values(
            'api_info_id').annotate(total=Count('release__api_case_id', distinct=True))
        return Coalesce(Subquery(bindings.values('total')[:1], output_field=IntegerField()), Value(0))

    @classmethod
    def with_count(cls, queryset):
        # 列表在分页之后调用；不 JOIN 放大主表，也不逐条执行 SQL。
        return queryset.annotate(bound_case_count=cls.count_expression())

    @classmethod
    def filter_range(cls, queryset, *, minimum=None, maximum=None):
        if minimum in (None, 0) and maximum is None:
            return queryset
        bindings = ApiCaseDetailed.objects.filter(api_info_id=OuterRef('pk'),
                                                  release__status__in=cls.ACTIVE_VERSION_STATES)
        if maximum == 0:
            return queryset.filter(~Exists(bindings))
        if minimum == 1 and maximum is None:
            return queryset.filter(Exists(bindings))
        queryset = queryset.alias(bound_case_count=cls.count_expression())
        if minimum is not None:
            queryset = queryset.filter(bound_case_count__gte=minimum)
        if maximum is not None:
            queryset = queryset.filter(bound_case_count__lte=maximum)
        return queryset
