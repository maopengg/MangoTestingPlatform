import type { TableColumnData } from '@arco-design/web-vue'
import type { PasswordDraft } from './types'
import type { UserConfigItem } from '@/api/user/profile-types'

export const personalSections = [
  { key: 'profile', title: '个人信息', icon: 'icon-user' },
  { key: 'access', title: '项目与角色权限', icon: 'icon-safe' },
  { key: 'subscriptions', title: '通知订阅', icon: 'icon-notification' },
  { key: 'config', title: '用户配置', icon: 'icon-settings' },
] as const
export type PersonalSection = typeof personalSections[number]['key']

export const notificationSubscriptionScrollX = 900
export const notificationSubscriptionColumns: TableColumnData[] = [
  { title: '分类', dataIndex: 'group', width: 130, ellipsis: true, tooltip: true },
  { title: '通知名称', dataIndex: 'name', width: 190, ellipsis: true, tooltip: true },
  { title: '说明', dataIndex: 'description', width: 460, ellipsis: true, tooltip: true },
  { title: '订阅状态', slotName: 'subscription', width: 120, align: 'center', fixed: 'right' },
]

export const userConfigValueTypes: Record<UserConfigItem['value_type'], string> = {
  string: '文本', number: '数字', boolean: '开关', json: 'JSON', environment: '环境',
}
export const userConfigScrollX = 1160
export const userConfigColumns: TableColumnData[] = [
  { title: '配置名称', dataIndex: 'name', width: 160, ellipsis: true, tooltip: true },
  { title: '配置标识', dataIndex: 'key', width: 160, ellipsis: true, tooltip: true },
  { title: '类型', dataIndex: 'value_type', slotName: 'value_type', width: 80, align: 'center' },
  { title: '当前值', dataIndex: 'display_value', slotName: 'display_value', width: 220, ellipsis: true, tooltip: true },
  { title: '说明', dataIndex: 'description', width: 240, ellipsis: true, tooltip: true },
  { title: '更新时间', dataIndex: 'updated_at', slotName: 'updated_at', width: 180, align: 'center' },
  { title: '操作', slotName: 'actions', width: 120, fixed: 'right', align: 'center' },
]

export const passwordFields: Array<{ key: keyof PasswordDraft; label: string; placeholder: string }> = [
  { key: 'password', label: '原始密码', placeholder: '请输入原始密码' },
  { key: 'email', label: '登录邮箱', placeholder: '请输入新的登录邮箱' },
  { key: 'new_password', label: '新密码', placeholder: '请输入新密码' },
  { key: 'confirm_password', label: '确认密码', placeholder: '请输入确认密码' },
]
