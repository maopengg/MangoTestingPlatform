from django.db.models import TextChoices


class NotificationTopicEnum(TextChoices):
    TASK_RESULT = 'task_result', '任务执行结果'
    REPORT_RESULT = 'report_result', '测试报告完成'
    API_RECORDING = 'api_recording', '接口录制结果'
    EXECUTOR_DEFAULT = 'executor_default', '执行器默认反馈'
    REQUIRED = 'required', '必要状态与安全提示'
