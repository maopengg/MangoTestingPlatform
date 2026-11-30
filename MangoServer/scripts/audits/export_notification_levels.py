"""Print the Web projection of the shared notification enum without Django startup."""

from mangotools.enums import NotificationLevelEnum


def render_notification_levels():
    rows = '\n'.join(f"  {item.name}: '{item.value}'," for item in NotificationLevelEnum)
    return ('// Generated from mangotools.enums.NotificationLevelEnum; validated by shared contract tests.\n'
            'export const NotificationLevelEnum = {\n' + rows + '\n} as const\n'
            'export type NotificationLevel = typeof NotificationLevelEnum[keyof typeof NotificationLevelEnum]\n')


if __name__ == '__main__':
    print(render_notification_levels(), end='')
