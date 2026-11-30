from django.db.models import TextChoices


class WebFeedbackKind(TextChoices):
    TASK_RESULT = 'task.result', '已确认任务结果'
    TASK_PROGRESS = 'task.progress', '活动任务快照'
    LEGACY_RESULT = 'legacy.result', '旧协议结果待确认'
    PROGRESS = 'operation.progress', '操作进度'
    EXECUTOR_STATE = 'executor.state', '执行器连接状态'
    NOTICE = 'notice', '普通反馈'
