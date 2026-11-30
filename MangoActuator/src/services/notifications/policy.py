from mangotools.enums import NotificationLevelEnum, TaskEnum



def normalize_notification_level(level=None) -> NotificationLevelEnum:
    if isinstance(level, NotificationLevelEnum):
        return level
    level = getattr(level, 'value', level)
    if isinstance(level, int):
        return {0: NotificationLevelEnum.ERROR, 1: NotificationLevelEnum.SUCCESS,
                2: NotificationLevelEnum.INFO, 3: NotificationLevelEnum.WARNING,
                4: NotificationLevelEnum.SUCCESS}.get(getattr(level, 'value', level), NotificationLevelEnum.INFO)
    return {'info': NotificationLevelEnum.INFO, 'debug': NotificationLevelEnum.INFO,
            'success': NotificationLevelEnum.SUCCESS, 'warning': NotificationLevelEnum.WARNING,
            'warn': NotificationLevelEnum.WARNING, 'error': NotificationLevelEnum.ERROR,
            'fail': NotificationLevelEnum.ERROR, 'critical': NotificationLevelEnum.ERROR,
            'response': NotificationLevelEnum.SUCCESS}.get(str(level or '').lower(), NotificationLevelEnum.INFO)


def execution_notification_level(status) -> NotificationLevelEnum:
    value = getattr(status, 'value', status)
    return {TaskEnum.FAIL.value: NotificationLevelEnum.ERROR,
            TaskEnum.SUCCESS.value: NotificationLevelEnum.SUCCESS,
            TaskEnum.WARNING.value: NotificationLevelEnum.WARNING,
            TaskEnum.STOPPED.value: NotificationLevelEnum.WARNING,
            TaskEnum.INFRASTRUCTURE_BLOCKED.value: NotificationLevelEnum.WARNING}.get(value, NotificationLevelEnum.INFO)
