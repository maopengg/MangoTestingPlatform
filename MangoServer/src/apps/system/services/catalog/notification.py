from src.apps.system.enums.notification import NotificationTopicEnum as Topic


NOTIFICATION_CATALOG = (
    {'key': Topic.TASK_RESULT.value, 'group': '测试执行', 'name': '任务执行结果',
     'description': '服务器确认的任务完成、失败、取消或超时结果', 'configurable': True},
    {'key': Topic.REPORT_RESULT.value, 'group': '测试执行', 'name': '测试报告完成',
     'description': '测试报告执行结束后的 Web 消息，不影响邮件、飞书等报告交付', 'configurable': True},
    {'key': Topic.API_RECORDING.value, 'group': '接口录制', 'name': '接口录制结果',
     'description': '录制接口的保存、重复跳过及告警反馈', 'configurable': True},
    {'key': Topic.EXECUTOR_DEFAULT.value, 'group': '始终接收', 'name': '执行器默认反馈',
     'description': '执行器现有结果回传、配置与操作反馈，保持原接收规则', 'configurable': False},
    {'key': Topic.REQUIRED.value, 'group': '始终接收', 'name': '必要状态与安全提示',
     'description': '连接、登录、当前操作反馈、任务进度与页面状态同步，不受订阅控制', 'configurable': False},
)


class NotificationCatalog:
    @staticmethod
    def configurable_keys():
        return frozenset(item['key'] for item in NOTIFICATION_CATALOG if item['configurable'])

    @staticmethod
    def items(disabled=()):
        return [{**item, 'default_enabled': True, 'enabled': item['key'] not in disabled
                 if item['configurable'] else True} for item in NOTIFICATION_CATALOG]
