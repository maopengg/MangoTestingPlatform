from src.apps.system.enums.executor import ExecutorTaskStatusEnum as TaskStatus
from mangotools.enums import NotificationLevelEnum as Level, TaskEnum
from src.apps.system.enums.web_feedback import WebFeedbackKind as Kind
from src.apps.system.enums.executor import ExecutorTaskTypeEnum as TaskType


class WebFeedbackPolicy:
    """展示级别不决定重试、任务终态或收件策略。新增消息种类必须显式登记。"""

    DEFAULT_LEVELS = {
        Kind.TASK_RESULT: Level.ERROR,
        Kind.TASK_PROGRESS: Level.INFO,
        Kind.LEGACY_RESULT: Level.INFO,
        Kind.PROGRESS: Level.INFO,
        Kind.EXECUTOR_STATE: Level.WARNING,
        Kind.NOTICE: Level.INFO,
    }
    TASK_LEVELS = {
        TaskStatus.SUCCESS.value: Level.SUCCESS,
        TaskStatus.CANCELLED.value: Level.WARNING,
        TaskStatus.FAILED.value: Level.ERROR,
        TaskStatus.INTERRUPTED.value: Level.ERROR,
        TaskStatus.TIMEOUT.value: Level.ERROR,
    }

    @staticmethod
    def task_label(task_type):
        return {
            TaskType.DATA_FACTORY_CLEANUP.value: '数据工厂清理',
            TaskType.EXECUTOR_COMMAND.value: '执行器操作',
            TaskType.LIVE_CONTROL.value: '实时工作区操作',
            TaskType.CONFIG_COMMAND.value: '执行器配置',
            TaskType.TEST_CONTROL.value: '测试控制',
            TaskType.API_EXECUTION.value: 'API测试',
            TaskType.PYTEST_EXECUTION.value: 'Pytest用例',
            TaskType.ELEMENT_CHECK.value: '元素检测',
            TaskType.ELEMENT_DEEP_CHECK.value: '元素深度检测',
            TaskType.ELEMENT_COLLECT.value: '元素采集',
            TaskType.PAGE_SCAN.value: '页面扫描',
            TaskType.PAGE_OPEN.value: '打开页面',
            TaskType.PAGE_STEP_DEBUG.value: 'UI步骤调试',
            TaskType.PAGE_STEP_NODE_DEBUG.value: 'UI步骤节点调试',
            TaskType.UI_CASE.value: 'UI用例',
            TaskType.UI_CASE_STEP.value: 'UI用例步骤',
            TaskType.AUTH_START.value: '启动授权采集',
            TaskType.AUTH_CAPTURE.value: '授权采集',
            TaskType.RECORDING.value: '接口录制',
            TaskType.PERF_EXECUTION.value: '性能测试',
        }.get(task_type, '后台任务')

    @staticmethod
    def execution_level(status):
        return {TaskEnum.SUCCESS.value: Level.SUCCESS, TaskEnum.FAIL.value: Level.ERROR,
                TaskEnum.WARNING.value: Level.WARNING, TaskEnum.STOPPED.value: Level.WARNING,
                TaskEnum.INFRASTRUCTURE_BLOCKED.value: Level.WARNING}.get(status, Level.INFO)

    @classmethod
    def level_for(cls, kind, *, status='', failed=False, reported_level=None):
        default = cls.DEFAULT_LEVELS[kind]
        reported = Level(reported_level) if reported_level is not None else None
        if kind == Kind.TASK_RESULT:
            return cls.TASK_LEVELS.get(status, default)
        if kind == Kind.EXECUTOR_STATE:
            return Level.SUCCESS if status == 'online' else Level.WARNING
        if kind == Kind.LEGACY_RESULT:
            return Level.WARNING if reported in (Level.WARNING, Level.ERROR) or (reported is None and failed) else Level.INFO
        if kind == Kind.PROGRESS and status == 'failed':
            return Level.ERROR
        if kind == Kind.NOTICE and reported is None and failed:
            return Level.ERROR
        return reported or default
