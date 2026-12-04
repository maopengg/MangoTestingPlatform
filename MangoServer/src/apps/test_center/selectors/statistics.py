from django.db.models import F


class ReportStatisticsSelector:
    @staticmethod
    def rows(queryset, fields, by_scenario):
        """只读取冻结的计数元数据，不加载完整摘要、场景树或结果文件。"""
        if not by_scenario:
            return queryset.values(*fields).iterator(chunk_size=2000)
        return queryset.annotate(
            statistics_counting_version=F('summary_data__meta__api_counting_version'),
            statistics_test_point_count=F('summary_data__meta__api_test_point_count'),
            statistics_test_point_counter=F('summary_data__meta__api_test_point_counter'),
            statistics_test_point_fallback=F('summary_data__meta__api_test_point_fallback'),
        ).values(*fields, 'statistics_counting_version', 'statistics_test_point_count',
                 'statistics_test_point_counter', 'statistics_test_point_fallback').iterator(chunk_size=2000)
