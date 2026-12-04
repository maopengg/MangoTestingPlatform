import type { MonitoringTaskRecord } from '@/api/monitoring/task'

export type ProductSelection = number | string | Array<number | string> | null

export interface TaskSearchItem {
  key: 'name' | 'project_product'
  label: string
  type: 'input' | 'cascader'
  value: ProductSelection
  placeholder: string
  reset(): void
}

export interface TaskEditorDraft {
  project_product: ProductSelection
  name: string
  description: string | null
  test_env: number | '' | null
  is_notice: 0 | 1
  notice_group: number | '' | null
  script_content: string
}

export interface NoticeOption { value: number; label: string }

export interface TaskEditorHandle {
  openCreate(product?: ProductSelection): void
  openEdit(record: unknown): void
  close(): void
}

export interface MonitoringTaskSnapshot extends Pick<MonitoringTaskRecord,
  'id' | 'name' | 'description' | 'test_env' | 'test_env_display' | 'is_notice' |
  'script_content' | 'status' | 'status_display' | 'pid' | 'started_at' | 'stopped_at' |
  'create_time' | 'update_time'> {
  project_product: { id: number; name: string; project: { id: number; name: string } | null }
  notice_group: Pick<NonNullable<MonitoringTaskRecord['notice_group']>, 'id' | 'name'> | null
  update_user: Pick<NonNullable<MonitoringTaskRecord['update_user']>, 'id' | 'name'> | null
}

export interface CodeEditorHandle { scrollToBottom(): void }
export interface TaskWorkspaceVersion { selection: number; version: number }
export interface TaskDemoHandle { open(): void; close(): void }
