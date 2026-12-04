import type { ProductCatalogRecord } from '@/api/system/projects/catalog-types'

export type ProductId = string | number
export interface ProductOption {
  value: ProductId
  label: string
}
export type ProductRecord = ProductCatalogRecord
export interface ProductDraft {
  project: ProductId | null
  name: string
  owners: ProductId[]
  ui_client_type: ProductId | null
  api_client_type: ProductId | null
  description: string
}
export interface ProductEditorHandle {
  open(record?: ProductRecord, projectId?: string): void
  close(): void
}
