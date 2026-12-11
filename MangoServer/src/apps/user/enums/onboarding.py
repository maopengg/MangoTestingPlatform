from django.db.models import TextChoices


class FirstLoginGuidePageEnum(TextChoices):
    HOME = 'home', '首页'
    PRODUCT = 'product', '产品配置'
    TEST_OBJECT = 'test_object', '测试对象'
    API_COVERAGE = 'api_coverage', '模块覆盖'
    API_SERVICE = 'api_service', '服务调用工作台'
    API_CASE = 'api_case', 'API 测试用例'
    API_CASE_DETAILS = 'api_case_details', '接口用例配置'
    UI_ELEMENTS = 'ui_elements', '页面元素配置'
    UI_STEPS = 'ui_steps', '页面步骤工作台'
    UI_CASE_DETAILS = 'ui_case_details', '界面用例配置'
    PYTEST_REPOSITORY = 'pytest_repository', 'Pytest 仓库管理'
    PYTEST_BINDING = 'pytest_binding', 'Pytest 项目绑定'
    PYTEST_CASE = 'pytest_case', 'Pytest 用例'
    REPORT = 'report', '测试报告详情'
    TASKS = 'tasks', '定时任务'
    DATA_TEMPLATE = 'data_template', '场景模板配置'
    PERF_SCENARIO = 'perf_scenario', '性能场景配置'
    EVALUATION_CASE = 'evaluation_case', '评测 Case 详情'
