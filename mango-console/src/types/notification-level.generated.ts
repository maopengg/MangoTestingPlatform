// Generated from mangotools.enums.NotificationLevelEnum; validated by shared contract tests.
export const NotificationLevelEnum = {
  INFO: 'info',
  SUCCESS: 'success',
  WARNING: 'warning',
  ERROR: 'error',
} as const
export type NotificationLevel = typeof NotificationLevelEnum[keyof typeof NotificationLevelEnum]
