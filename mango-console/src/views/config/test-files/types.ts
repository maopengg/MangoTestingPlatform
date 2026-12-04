import type { TestFileListRecord } from '@/api/system/resources/file-data'

export type ProductSelection = string | number | Array<string | number> | null
export type TestFileRecord = TestFileListRecord
export interface TestFileDraft {
  project_product: ProductSelection
  allow_download: boolean
}
export interface TestFileEditorHandle {
  open(record: TestFileRecord): void
  close(): void
}
export interface TestFileUploadHandle {
  open(product?: string | number | null): void
  close(): void
}
