from django.db.models import TextChoices


class FirstLoginGuidePageEnum(TextChoices):
    HOME = 'home', '首页'
    UI_PAGE = 'ui_page', 'UI 页面'
    UI_ELEMENTS = 'ui_elements', 'UI 元素'
    UI_STEPS = 'ui_steps', 'UI 步骤'
    UI_CASE = 'ui_case', 'UI 用例'
    UI_CASE_DETAILS = 'ui_case_details', 'UI 用例详情'
    API_CASE = 'api_case', 'API 用例'
    API_CASE_DETAILS = 'api_case_details', 'API 用例详情'
    REPORT = 'report', '执行报告'
    TASKS = 'tasks', '定时任务'
