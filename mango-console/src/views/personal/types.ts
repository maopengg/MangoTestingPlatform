import type { UserDirectoryRow } from '@/api/user/profile-types'

export interface PersonalProfile extends Pick<UserDirectoryRow, 'id' | 'name' | 'username' | 'ip'> {
  roleName: string | null
  departmentNames: string[]
  requiresEmailMigration: boolean
  createdAt: string | null
  updatedAt: string | null
}
export interface PasswordDraft { password: string; email: string; new_password: string; confirm_password: string }
export interface PasswordDialogHandle { open(): void; close(): void }
