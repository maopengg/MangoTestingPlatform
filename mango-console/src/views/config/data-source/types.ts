import type { DataSourceRecord, SourceBinding, SourceExtraConfig } from '@/api/system/resources/data-source'

export interface SourceDraft {
  source_category: number | null
  db_type: number | null
  display_name: string
  host: string
  port: string | number
  file_path: string
  user: string
  password: string
  extra_config: SourceExtraConfig
}

export interface SourceBindingRow extends SourceBinding { project_product_path: string }
export interface SourceEditorHandle {
  open(record?: DataSourceRecord): void
  close(): void
}
