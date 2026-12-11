from types import SimpleNamespace

from mangotools.enums import TaskEnum

from src.apps.test_center.enums import TestCaseTypeEnum
from src.apps.test_center.enums.reporting import ApiCountingVersionEnum


class ApiReportCountingService:
    """单报告沿用创建时快照；首页汇总可按当前口径投影，不改写历史报告。"""

    @staticmethod
    def execution_metadata(*, by_scenario, scene_count, point_ids):
        point_ids = list(dict.fromkeys(point_ids))
        return {
            'api_count_by_scenario': by_scenario,
            'api_scene_count': scene_count,
            'api_counting_version': ApiCountingVersionEnum.TEST_POINTS.value,
            'api_test_point_ids': point_ids,
            'api_test_point_count': max(len(point_ids), 1),
            'api_test_point_fallback': not point_ids,
        }

    @staticmethod
    def metadata(detail):
        summary = detail.get('summary_data') if isinstance(detail, dict) else getattr(detail, 'summary_data', None)
        meta = summary.get('meta') if isinstance(summary, dict) else None
        return meta if isinstance(meta, dict) else {}

    @classmethod
    def test_point_version(cls, detail):
        return cls.metadata(detail).get('api_counting_version') == ApiCountingVersionEnum.TEST_POINTS.value

    @classmethod
    def test_point_mode(cls, detail):
        return cls.test_point_version(detail) and cls.metadata(detail).get('api_count_by_scenario') is True

    @classmethod
    def label(cls, rows):
        api_rows = [row for row in rows if row.get('type') == TestCaseTypeEnum.API.value]
        if not api_rows:
            return ''
        if any(cls.test_point_mode(row) for row in api_rows):
            return 'API 测试点'
        if any(cls.metadata(row).get('api_count_by_scenario') is not False for row in api_rows):
            return 'API 场景（历史口径）'
        return 'API Case'

    @classmethod
    def test_point_counter(cls, detail, children):
        ids = {str(value) for value in cls.metadata(detail).get('api_test_point_ids', [])}
        counts = {'success': 0, 'fail': 0, 'warning': 0}
        keys = {TaskEnum.SUCCESS.value: 'success', TaskEnum.FAIL.value: 'fail', TaskEnum.WARNING.value: 'warning'}
        if not ids and cls.metadata(detail).get('api_test_point_fallback') is True:
            status = detail.get('status') if isinstance(detail, dict) else detail.status
            if status in keys:
                counts[keys[status]] = 1
            return counts
        latest = {}
        for child in children if isinstance(children, list) else []:
            if isinstance(child, dict) and str(child.get('parameter_id')) in ids:
                latest[str(child['parameter_id'])] = child
        for child in latest.values():
            key = keys.get(child.get('status'))
            if key:
                counts[key] += 1
        return counts

    @staticmethod
    def by_scenario(detail):
        summary = getattr(detail, 'summary_data', None)
        meta = summary.get('meta') if isinstance(summary, dict) else None
        return not (isinstance(meta, dict) and meta.get('api_count_by_scenario') is False)

    @classmethod
    def empty_summary(cls, detail):
        summary = getattr(detail, 'summary_data', None)
        meta = summary.get('meta') if isinstance(summary, dict) else None
        kept = {key: meta[key] for key in ('api_count_by_scenario', 'api_scene_count',
            'api_counting_version', 'api_test_point_ids', 'api_test_point_count', 'api_test_point_fallback',
            'recovery_history', 'ever_dispatched') if isinstance(meta, dict) and key in meta}
        if getattr(detail, 'push_time', None) or isinstance(meta, dict) and meta.get('dispatch_started_at'):
            kept['ever_dispatched'] = True
        return {'children': None, 'meta': kept} if kept else None

    @classmethod
    def counter(cls, detail, scene_counts):
        if cls.by_scenario(detail):
            return scene_counts
        counts = {'success': 0, 'fail': 0, 'warning': 0}
        if detail.status in (TaskEnum.STAY_BEGIN.value, TaskEnum.PROCEED.value, TaskEnum.STOPPED.value):
            return counts
        if scene_counts.get('fail') or detail.status == TaskEnum.FAIL.value:
            counts['fail'] = 1
        elif scene_counts.get('warning') or detail.status == TaskEnum.WARNING.value:
            counts['warning'] = 1
        elif detail.status == TaskEnum.SUCCESS.value:
            counts['success'] = 1
        return counts

    @staticmethod
    def scene_counter(status, children, total):
        counts = {'success': 0, 'fail': 0, 'warning': 0}
        status_keys = {TaskEnum.SUCCESS.value: 'success', TaskEnum.FAIL.value: 'fail',
                       TaskEnum.WARNING.value: 'warning'}
        if isinstance(children, list):
            for child in children:
                if isinstance(child, dict):
                    counts[status_keys.get(child.get('status'), 'fail')] += 1
        missing = max(total - sum(counts.values()), 0)
        if status in status_keys:
            key = 'warning' if children else 'fail'
            counts[key] += missing
        return counts

    @classmethod
    def statistics_rows(cls, rows, by_scenario):
        """首页跨报告汇总按当前口径投影；单报告仍使用原快照。"""
        for original in rows:
            row = dict(original)
            if row.get('type') != TestCaseTypeEnum.API.value:
                yield row
                continue
            counts = {key: max(int(row.get(key) or 0), 0) for key in ('success', 'fail', 'warning')}
            if not by_scenario:
                detail = SimpleNamespace(status=row['status'], summary_data={
                    'meta': {'api_count_by_scenario': False}})
                row.update(cls.counter(detail, counts), case_sum=1)
            elif row.get('statistics_counting_version') == ApiCountingVersionEnum.TEST_POINTS.value:
                counter = row.get('statistics_test_point_counter') or {'success': 0, 'fail': 0, 'warning': 0}
                total = int(row.get('statistics_test_point_count') or 0)
                if total == 0 or row.get('statistics_test_point_fallback') is True:
                    counter = cls.counter(SimpleNamespace(status=row['status'], summary_data={
                        'meta': {'api_count_by_scenario': False}}), counts)
                row.update(counter, case_sum=max(total, 1),
                           statistics_test_points=True)
            elif by_scenario:
                # 首页按当前规则投影：无历史标记时按执行实例兜底，不读取当前资产猜测历史。
                detail = SimpleNamespace(status=row['status'], summary_data={'meta': {'api_count_by_scenario': False}})
                row.update(cls.counter(detail, counts), case_sum=1, statistics_test_points=True)
            yield row
