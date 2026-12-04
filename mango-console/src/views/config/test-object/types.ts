import type { TestObjectListRecord, TestTargetConfig } from '@/api/system/resources/test-object'
export type TargetId = string | number
export type ProductSelection = TargetId | TargetId[] | null
export type ProbeAddress = TestObjectListRecord['network_test_addresses'][number]
export type TestObjectRecord = TestObjectListRecord
export interface TestObjectDraft {
  project_product: ProductSelection
  name: string
  environment: TargetId | null
  auto_type: TargetId | null
  legacyMode: boolean
  legacyValue: string
  targetConfig: TestTargetConfig
}
export interface TestObjectEditorHandle {
  open(record?: TestObjectRecord, product?: TargetId | null): void
  close(): void
}
export interface ConnectionDialogHandle {
  open(record: TestObjectRecord): void
  close(): void
}
