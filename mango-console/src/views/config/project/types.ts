import type { ProjectCatalogRecord } from '@/api/system/projects/catalog-types'

export type ProjectRecord = ProjectCatalogRecord
export interface ProjectDraft {
  name: string
}
export interface ProjectUserOption {
  value: number | string
  label: string
}
