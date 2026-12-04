import type { RoleRecord } from './role-types'

export interface UserApiKey { api_key: string }

export interface PersonalAccessNode { key: string; title: string; children?: PersonalAccessNode[] }
export interface PersonalAccess {
  role_name: string
  role_description: string
  is_super_admin: boolean
  unrestricted_projects: boolean
  project_tree: PersonalAccessNode[]
  menu_tree: PersonalAccessNode[]
  product_count: number
  menu_count: number
}

export type ConfigValue = null | string | number | boolean | ConfigValue[] | { [key: string]: ConfigValue }
export interface UserConfigItem {
  key: string
  name: string
  value: ConfigValue
  value_type: 'string' | 'number' | 'boolean' | 'json' | 'environment'
  description: string
  clearable: boolean
  updated_at: string | null
}
export interface UserReference {
  id: number
  name: string
  username: string
}

export interface UserSavedRecord extends UserReference {
  role: number | null
  ip: string | null
  update_user: number | null
  selected_environment: number | null
  is_super_admin: boolean
  create_time: string
  update_time: string
}

export type UserDirectoryRow = Omit<UserSavedRecord, 'role' | 'update_user'> & {
  role: RoleRecord | null
  update_user: UserReference | null
  departments: { id: number; name: string }[]
  department_ids: number[]
  requires_email_login_migration: boolean
}
