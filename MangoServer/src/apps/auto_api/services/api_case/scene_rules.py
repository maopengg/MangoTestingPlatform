"""用例执行场景组合规则，不依赖 HTTP 或数据库。"""
from src.apps.auto_api.enums.case import ApiCaseScenarioTagEnum as Tag
from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.exceptions.definitions import CASE_EXECUTION_SCENE_COMBINATION_INVALID


class ExecutionScenePolicy:
    @staticmethod
    def constraints():
        return {
            'exclusive_tags': [Tag.STABILITY_MONITORING.value, Tag.TEMPORARY_VALIDATION.value,
                               Tag.PERFORMANCE_TEST.value, Tag.EFFECTIVENESS_TEST.value],
            'exclusive_pairs': [[Tag.PRODUCTION_INSPECTION.value, Tag.PRODUCTION_REGRESSION.value]],
            'description': '常规验证可多选并搭配生产巡检或生产回归；生产巡检与生产回归互斥；'
                           '稳定性监测、临时验证、性能测试、效果评测均须单独选择。',
        }

    @classmethod
    def conflict_message(cls, tags):
        values = set(tags or [])
        rules = cls.constraints()
        titles = Tag.obj()
        if len(values) > 1:
            for tag in rules['exclusive_tags']:
                if tag in values:
                    return f'“{titles[tag]}”必须单独选择，不能与其他执行场景组合'
        for left, right in rules['exclusive_pairs']:
            if left in values and right in values:
                return f'“{titles[left]}”与“{titles[right]}”不能同时选择'
        return None

    @classmethod
    def validate(cls, tags):
        message = cls.conflict_message(tags)
        if message:
            raise AutoApiError(CASE_EXECUTION_SCENE_COMBINATION_INVALID, value=(message,))
        return tags
