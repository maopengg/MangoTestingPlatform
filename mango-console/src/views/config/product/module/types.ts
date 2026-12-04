import type { ModuleListRecord } from '@/api/system/projects/module-types'

export type ModuleRecord = ModuleListRecord
export interface ModuleDraft {
  id: number | null
  name: string
  parent: number | null
  parentName: string
  level: ModuleListRecord['level']
}
export interface ModuleEditorHandle {
  create(parent?: ModuleRecord): void
  edit(record: ModuleRecord): void
  close(): void
}
