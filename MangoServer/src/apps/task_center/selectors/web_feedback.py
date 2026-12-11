from django.db.models.fields.json import KeyTransform

from src.apps.system.enums import ExecutorTaskStatusEnum, ExecutorTaskTypeEnum, ServerApiCommandEnum
from src.apps.auto_ui.selectors.querysets import UiQuerySelector
from src.apps.auto_api.selectors.querysets import ApiQuerySelector
from src.apps.auto_pytest.selectors.querysets import PytestQuerySelector
from src.apps.data_factory.selectors.querysets import DataFactoryQuerySelector
from src.apps.task_center.selectors.querysets import TaskCenterQuerySelector
from src.apps.test_center.selectors.querysets import TestCenterQuerySelector


class WebFeedbackTaskSelector:
    @staticmethod
    def active(user_id):
        # 仅本人元数据及 JSON 内的名称标量，不读取完整 payload/result_data。
        rows = list(TaskCenterQuerySelector.executor_tasks().filter(created_by_id=user_id)
                    .exclude(status__in=ExecutorTaskStatusEnum.terminal_values())
                    .order_by('-id').values('id', 'task_type', 'status', 'business_type', 'business_id',
                                           'update_time', display_name=KeyTransform('name',
                                               KeyTransform('func_args', 'payload')),
                                           root_name=KeyTransform('name', 'payload'),
                                           page_name=KeyTransform('page_name', KeyTransform('func_args', 'payload')),
                                           scenario_name=KeyTransform('name', KeyTransform('scenario',
                                               KeyTransform('func_args', 'payload'))),
                                           suite_id=KeyTransform('test_suite_id', KeyTransform('func_args', 'payload')))[:101])
        return WebFeedbackTaskSelector.with_task_names(WebFeedbackTaskSelector.with_names(rows), user_id)

    @staticmethod
    def with_task_names(rows, user_id):
        suite_ids = {}
        for row in rows:
            suite_id = row.get('suite_id')
            if isinstance(suite_id, str) and len(suite_id) <= 19 and suite_id.isascii() and suite_id.isdecimal():
                suite_id = int(suite_id)
            if type(suite_id) is int and 0 < suite_id <= 2**63 - 1:
                suite_ids[row['id']] = suite_id
        if not suite_ids:
            return rows
        suites = TestCenterQuerySelector.test_suite().filter(
            user_id=user_id, id__in=set(suite_ids.values()),
        ).values_list('id', 'execution_name', 'tasks__name')
        names = {suite_id: (execution_name or '').strip() or (task_name or '').strip()
                 for suite_id, execution_name, task_name in suites}
        for row in rows:
            row['task_name'] = names.get(suite_ids.get(row['id']), '')
        return rows

    @staticmethod
    def name_source(row):
        kind = row['task_type']
        ui_sources = {
            ExecutorTaskTypeEnum.UI_CASE.value: UiQuerySelector.ui_case,
            ExecutorTaskTypeEnum.UI_CASE_STEP.value: UiQuerySelector.ui_case,
            ExecutorTaskTypeEnum.PAGE_STEP_DEBUG.value: UiQuerySelector.page_steps,
            ExecutorTaskTypeEnum.PAGE_OPEN.value: UiQuerySelector.page,
            ExecutorTaskTypeEnum.PAGE_SCAN.value: UiQuerySelector.page,
            ExecutorTaskTypeEnum.ELEMENT_CHECK.value: UiQuerySelector.page_element,
            ExecutorTaskTypeEnum.ELEMENT_DEEP_CHECK.value: UiQuerySelector.page_element,
            ExecutorTaskTypeEnum.AUTH_START.value: UiQuerySelector.ui_auth_config,
            ExecutorTaskTypeEnum.AUTH_CAPTURE.value: UiQuerySelector.ui_auth_config,
        }
        if kind in ui_sources:
            return ui_sources[kind], 'name'
        if kind == ExecutorTaskTypeEnum.PYTEST_EXECUTION.value:
            return PytestQuerySelector.pytest_case, 'name'
        if kind == ExecutorTaskTypeEnum.DATA_FACTORY_CLEANUP.value:
            return DataFactoryQuerySelector.data_factory_execution, 'template__name'
        if kind == ExecutorTaskTypeEnum.API_EXECUTION.value:
            if row['business_type'] == ServerApiCommandEnum.API_INFO.value:
                return ApiQuerySelector.api_info, 'name'
            if row['business_type'] == ServerApiCommandEnum.API_CASE.value:
                return ApiQuerySelector.api_case, 'name'
        return None

    @staticmethod
    def with_names(rows):
        groups = {}
        for row in rows:
            row['display_name'] = next((row.get(key).strip() for key in
                ('display_name', 'root_name', 'page_name', 'scenario_name')
                if isinstance(row.get(key), str) and row[key].strip()), None)
            if row['display_name'] or not row.get('business_id'):
                continue
            source = WebFeedbackTaskSelector.name_source(row)
            if source:
                groups.setdefault(source, []).append(row)
        # 每种业务资产一次批量查名称，不逐任务查询，也不改历史执行数据。
        for (query, field), tasks in groups.items():
            names = dict(query().filter(id__in={row['business_id'] for row in tasks}).values_list('id', field))
            for row in tasks:
                row['display_name'] = names.get(row['business_id'])
        return rows
