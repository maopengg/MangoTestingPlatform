
from src.apps.user.enums.onboarding import FirstLoginGuidePageEnum


USER_GUIDE_CONFIG_ITEMS = {
    f'first_login_guide_{page.value}': {
        'name': f'{page.label}使用引导', 'value_type': 'boolean',
        'description': f'清除记录后，再次进入{page.label}页面时重新展示引导',
        'clearable': True,
    }
    for page in FirstLoginGuidePageEnum
}

USER_CONFIG_ITEMS = {
    **USER_GUIDE_CONFIG_ITEMS,
    'notification_subscriptions': {'name': '通知订阅', 'value_type': 'json',
                                 'description': '主动通知的关闭项；清除此项恢复默认全部订阅', 'clearable': True},
    'selected_environment': {'name': '被测环境', 'value_type': 'environment', 'description': '当前用户执行时默认使用的被测环境', 'clearable': True},
    'interface': {'name': '界面偏好', 'value_type': 'json', 'description': '主题、布局与显示密度', 'clearable': True},
}

# 子资产沿所属父记录取得产品范围；可空的多类归属使用多个路径。
RELATED_PRODUCT_SCOPE_PATHS = {
    'auto_ui.pageelement': ('page__project_product_id',),
    'auto_ui.pagestepsdetailed': ('page_step__project_product_id',),
    'auto_ui.uicasestepsdetailed': ('case__project_product_id',),
    'auto_api.apicasedetailed': ('release__api_case__project_product_id',),
    'auto_api.apicaserelease': ('api_case__project_product_id',),
    'auto_api.apicasedetailedparameter': ('case_detailed__release__api_case__project_product_id',),
    'auto_api.grpcmethoddefinition': ('service__project_product_id',),
    'auto_data_factory.datafactorydatasourcebinding': ('datasource_alias__project_product_id',),
    'auto_data_factory.datafactoryfield': ('entity__project_product_id',),
    'auto_data_factory.datafactorycaseconfig': ('template__project_product_id',),
    'auto_data_factory.datafactoryexecutionitem': ('execution__project_product_id',),
    'task_center.tasksdetails': ('task__project_product_id',),
    'task_center.schedulefire': ('task__project_product_id', 'group_execution__project_product_id', 'test_suite__project_product_id'),
    'monitoring.monitoringreport': ('task__project_product_id',),


}
